from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import (
    AlarmModel,
    SensorModel,
    SensorReadingModel,
    ThresholdModel,
)
from app.errors import ApiError
from app.services.alarm_engine import (
    classify_sensor_reading,
    evaluate_alarm_lifecycle,
)


class SensorReadingIn(BaseModel):
    sensor_id: str
    value: float | None = None
    raw_value: float | None = None
    timestamp: datetime | None = None
    quality: Literal["good", "stale", "bad"] | None = None


class IngestReadingsRequest(BaseModel):
    source: Literal["ingested"] = "ingested"
    readings: list[SensorReadingIn] = Field(min_length=1)


def _ensure_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def scale_4_to_20ma(
    raw_ma: float,
    range_min: float | None,
    range_max: float | None,
) -> tuple[float | None, str]:
    """Scale 4-20 mA signal to engineering units and flag open-loop/out-of-range faults."""
    if not math.isfinite(raw_ma):
        return None, "bad"
    if raw_ma < 3.5 or raw_ma > 20.5:
        # NAMUR NE43 style out-of-range / broken wire detection
        return None, "bad"
    if range_min is None or range_max is None:
        return round(raw_ma, 3), "good"
    clamped_ma = max(4.0, min(20.0, raw_ma))
    eng = ((clamped_ma - 4.0) / 16.0) * (range_max - range_min) + range_min
    return round(float(eng), 3), "good"


def preprocess_reading(
    sensor: SensorModel,
    threshold: ThresholdModel | None,
    value: float | None,
    raw_value: float | None,
    requested_quality: str | None,
    currently_active_severity: str | None,
) -> tuple[float | None, float | None, str, str, str]:
    """Validate and preprocess a raw or engineering sensor reading using NumPy."""
    quality = requested_quality or "good"

    if sensor.kind == "switch":
        bit_src = value if value is not None else raw_value
        if bit_src is None or not math.isfinite(bit_src) or bit_src not in (0, 1, 0.0, 1.0):
            return None, None, "INVALID", "no_data", "bad"
        bit = int(bit_src)
        display_state = (
            (sensor.healthy_state or "OK")
            if bit == 1
            else (sensor.fault_state or "FAULT")
        )
        status = classify_sensor_reading(
            sensor, threshold, float(bit), quality, currently_active_severity
        )
        return float(bit), float(bit), display_state, status, quality

    # Analog transmitter path
    eng_value: float | None = value
    out_raw: float | None = raw_value

    if sensor.signal_type == "4-20mA":
        if eng_value is None and out_raw is not None:
            eng_value, ma_quality = scale_4_to_20ma(
                out_raw, sensor.range_min, sensor.range_max
            )
            if ma_quality == "bad":
                quality = "bad"
        elif eng_value is not None and out_raw is None and math.isfinite(eng_value):
            if sensor.range_min is not None and sensor.range_max is not None:
                span = sensor.range_max - sensor.range_min
                if span > 0:
                    clamped = max(sensor.range_min, min(sensor.range_max, eng_value))
                    out_raw = round(4.0 + ((clamped - sensor.range_min) / span) * 16.0, 2)

    if eng_value is None or not math.isfinite(eng_value):
        return None, out_raw, "NO DATA", "no_data", "bad"

    arr_val = float(np.round(eng_value, 3))
    if sensor.range_min is not None and sensor.range_max is not None:
        # Allow minor over/under-range tolerance (5% span) before flagging bad sensor signal
        span = max(1e-6, sensor.range_max - sensor.range_min)
        if arr_val < sensor.range_min - 0.05 * span or arr_val > sensor.range_max + 0.05 * span:
            quality = "bad"

    display_state = f"{arr_val} {sensor.unit}" if sensor.unit else str(arr_val)
    status = classify_sensor_reading(
        sensor, threshold, arr_val, quality, currently_active_severity
    )
    return arr_val, out_raw, display_state, status, quality


def ingest_sensor_batch(
    session: Session,
    readings: list[SensorReadingIn],
    source: Literal["ingested", "simulated"],
) -> list[SensorReadingModel]:
    """Preprocess, store, and evaluate thresholds/alarms for a batch of readings."""
    if not readings:
        return []

    sensors = {
        s.sensor_id: s
        for s in session.execute(select(SensorModel)).scalars().all()
    }
    thresholds = {
        t.sensor_id: t
        for t in session.execute(select(ThresholdModel)).scalars().all()
    }
    active_alarms = {
        a.sensor_id: a
        for a in session.execute(
            select(AlarmModel).where(
                AlarmModel.reset.is_(False),
                AlarmModel.condition_present.is_(True),
            )
        ).scalars().all()
    }

    stored: list[SensorReadingModel] = []
    for item in readings:
        sensor = sensors.get(item.sensor_id)
        if sensor is None:
            raise ApiError(
                status_code=404,
                code="SENSOR_NOT_FOUND",
                message=f"Unknown sensor_id '{item.sensor_id}'.",
            )

        ts = _ensure_utc(item.timestamp)
        threshold = thresholds.get(item.sensor_id)
        active = active_alarms.get(item.sensor_id)
        active_sev = active.severity if (active and active.condition_present) else None

        val, raw_val, display_state, status, quality = preprocess_reading(
            sensor=sensor,
            threshold=threshold,
            value=item.value,
            raw_value=item.raw_value,
            requested_quality=item.quality,
            currently_active_severity=active_sev,
        )

        row = SensorReadingModel(
            sensor_id=sensor.sensor_id,
            ts=ts,
            value=val,
            raw_value=raw_val,
            display_state=display_state,
            status=status,
            quality=quality,
            source=source,
        )
        session.add(row)
        stored.append(row)

        evaluate_alarm_lifecycle(
            session=session,
            sensor=sensor,
            threshold=threshold,
            value=val,
            display_state=display_state,
            status=status,
            ts=ts,
            source=source,
        )

    session.commit()
    return stored


def get_latest_reading_for_sensor(
    session: Session,
    sensor_id: str,
    preferred_source: str | None = None,
) -> SensorReadingModel | None:
    stmt = select(SensorReadingModel).where(SensorReadingModel.sensor_id == sensor_id)
    if preferred_source is not None:
        stmt = stmt.where(SensorReadingModel.source == preferred_source)
    stmt = stmt.order_by(desc(SensorReadingModel.ts), desc(SensorReadingModel.id)).limit(1)
    return session.execute(stmt).scalar_one_or_none()


def downsample_history_points(
    rows: list[SensorReadingModel],
    max_points: int,
) -> list[tuple[str, float | None]]:
    """Convert ordered rows into at most max_points [iso_ts, value] pairs via Pandas/NumPy."""
    if not rows:
        return []
    if len(rows) <= max_points:
        return [
            (
                (r.ts.replace(tzinfo=timezone.utc) if r.ts.tzinfo is None else r.ts.astimezone(timezone.utc)).isoformat(),
                r.value,
            )
            for r in rows
        ]

    df = pd.DataFrame(
        {
            "ts": [
                (r.ts.replace(tzinfo=timezone.utc) if r.ts.tzinfo is None else r.ts.astimezone(timezone.utc)).isoformat()
                for r in rows
            ],
            "value": [r.value for r in rows],
        }
    )
    indices = np.linspace(0, len(df) - 1, num=max_points, dtype=int)
    indices = np.unique(indices)
    sampled = df.iloc[indices]
    return [
        (str(row.ts), None if pd.isna(row.value) else float(row.value))
        for row in sampled.itertuples(index=False)
    ]

