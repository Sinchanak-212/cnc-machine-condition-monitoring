from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.db.models import SensorModel, SensorReadingModel, ThresholdModel
from app.errors import ApiError
from app.routers.health import get_db_session
from app.schemas.common import DataSource
from app.schemas.sensors import (
    SensorCurrentItemOut,
    SensorHistoryResponse,
    SensorLimitsSummaryOut,
    SensorMetadataOut,
    SensorsCurrentResponse,
    SensorsResponse,
    SensorThresholdsOut,
)
from app.services.ingestion import (
    IngestReadingsRequest,
    downsample_history_points,
    get_latest_reading_for_sensor,
    ingest_sensor_batch,
)

router = APIRouter(tags=["sensors"])


def _parse_iso(value: str | None, param_name: str) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise ApiError(
            status_code=422,
            code="INVALID_TIMESTAMP",
            message=f"Invalid ISO-8601 timestamp for '{param_name}': {value}",
        ) from exc


def _resolve_active_source(request: Request, db: Session) -> str | None:
    """Keep real ingested telemetry strictly separate from demo simulated data."""
    settings = request.app.state.settings
    if getattr(request.app.state, "simulator_running", False) or settings.enable_simulator:
        # Check if simulator has readings; never mix with ingested
        sim_exists = db.execute(
            select(SensorReadingModel.id)
            .where(SensorReadingModel.source == "simulated")
            .limit(1)
        ).scalar_one_or_none()
        if sim_exists is not None:
            return "simulated"
    ingested_exists = db.execute(
        select(SensorReadingModel.id)
        .where(SensorReadingModel.source == "ingested")
        .limit(1)
    ).scalar_one_or_none()
    if ingested_exists is not None:
        return "ingested"
    return None


@router.get("/sensors", response_model=SensorsResponse)
def list_sensors(
    request: Request,
    db: Session = Depends(get_db_session),
) -> SensorsResponse:
    settings = request.app.state.settings
    sensors = db.execute(
        select(SensorModel).order_by(asc(SensorModel.sort_order))
    ).scalars().all()
    thresholds = {
        t.sensor_id: t
        for t in db.execute(select(ThresholdModel)).scalars().all()
    }

    items: list[SensorMetadataOut] = []
    for s in sensors:
        th = thresholds.get(s.sensor_id)
        items.append(
            SensorMetadataOut(
                sensor_id=s.sensor_id,
                name=s.name,
                subsystem=s.subsystem,
                kind=s.kind,  # type: ignore[arg-type]
                signal_type=s.signal_type,
                unit=s.unit,
                range_min=s.range_min,
                range_max=s.range_max,
                healthy_state=s.healthy_state,
                plc_address_example=s.plc_address_example,
                thresholds=SensorThresholdsOut(
                    comparison=th.comparison if th else "equals",  # type: ignore[arg-type]
                    warning_value=th.warning_value if th else None,
                    alarm_value=th.alarm_value if th else None,
                    hysteresis=th.hysteresis if th else None,
                    on_delay_s=th.on_delay_s if th else None,
                    is_example=th.is_example if th else True,
                ),
            )
        )

    return SensorsResponse(machine_id=settings.machine_id, items=items)


@router.get("/sensors/current", response_model=SensorsCurrentResponse)
def get_sensors_current(
    request: Request,
    db: Session = Depends(get_db_session),
) -> SensorsCurrentResponse:
    settings = request.app.state.settings
    now = datetime.now(timezone.utc)
    active_source = _resolve_active_source(request, db)
    sensors = db.execute(
        select(SensorModel).order_by(asc(SensorModel.sort_order))
    ).scalars().all()
    thresholds = {
        t.sensor_id: t
        for t in db.execute(select(ThresholdModel)).scalars().all()
    }

    items: list[SensorCurrentItemOut] = []
    for s in sensors:
        th = thresholds.get(s.sensor_id)
        latest = (
            get_latest_reading_for_sensor(db, s.sensor_id, active_source)
            if active_source is not None
            else None
        )

        if latest is None:
            items.append(
                SensorCurrentItemOut(
                    sensor_id=s.sensor_id,
                    name=s.name,
                    subsystem=s.subsystem,
                    kind=s.kind,  # type: ignore[arg-type]
                    unit=s.unit,
                    value=None,
                    raw_value=None,
                    display_state="NO DATA",
                    status="no_data",
                    quality="bad",
                    timestamp=now.isoformat(),
                    limits=SensorLimitsSummaryOut(
                        comparison=th.comparison if th else None,  # type: ignore[arg-type]
                        warning_value=th.warning_value if th else None,
                        alarm_value=th.alarm_value if th else None,
                        is_example=th.is_example if th else True,
                    ),
                )
            )
            continue

        ts = (
            latest.ts.replace(tzinfo=timezone.utc)
            if latest.ts.tzinfo is None
            else latest.ts.astimezone(timezone.utc)
        )
        age_s = (now - ts).total_seconds()
        quality = latest.quality
        if quality == "good" and age_s > settings.stale_after_seconds:
            quality = "stale"

        items.append(
            SensorCurrentItemOut(
                sensor_id=s.sensor_id,
                name=s.name,
                subsystem=s.subsystem,
                kind=s.kind,  # type: ignore[arg-type]
                unit=s.unit,
                value=latest.value,
                raw_value=latest.raw_value,
                display_state=latest.display_state,
                status=latest.status,  # type: ignore[arg-type]
                quality=quality,  # type: ignore[arg-type]
                timestamp=ts.isoformat(),
                limits=SensorLimitsSummaryOut(
                    comparison=th.comparison if th else None,  # type: ignore[arg-type]
                    warning_value=th.warning_value if th else None,
                    alarm_value=th.alarm_value if th else None,
                    is_example=th.is_example if th else True,
                ),
            )
        )

    return SensorsCurrentResponse(
        machine_id=settings.machine_id,
        as_of=now.isoformat(),
        source=(active_source or "none"),  # type: ignore[arg-type]
        items=items,
    )


@router.get("/sensors/{sensor_id}/history", response_model=SensorHistoryResponse)
def get_sensor_history(
    sensor_id: str,
    request: Request,
    from_ts: str | None = Query(default=None, alias="from"),
    to_ts: str | None = Query(default=None, alias="to"),
    max_points: int = Query(default=120, ge=2, le=2000),
    db: Session = Depends(get_db_session),
) -> SensorHistoryResponse:
    sensor = db.get(SensorModel, sensor_id)
    if sensor is None:
        raise ApiError(
            status_code=404,
            code="SENSOR_NOT_FOUND",
            message=f"Unknown sensor_id '{sensor_id}'.",
        )

    active_source = _resolve_active_source(request, db)
    if active_source is None:
        return SensorHistoryResponse(
            sensor_id=sensor.sensor_id,
            unit=sensor.unit,
            source="none",
            points=[],
        )

    start_dt = _parse_iso(from_ts, "from")
    end_dt = _parse_iso(to_ts, "to")

    stmt = select(SensorReadingModel).where(
        SensorReadingModel.sensor_id == sensor_id,
        SensorReadingModel.source == active_source,
    )
    if start_dt is not None:
        stmt = stmt.where(SensorReadingModel.ts >= start_dt)
    if end_dt is not None:
        stmt = stmt.where(SensorReadingModel.ts <= end_dt)
    stmt = stmt.order_by(asc(SensorReadingModel.ts), asc(SensorReadingModel.id))

    rows = db.execute(stmt).scalars().all()
    points = downsample_history_points(rows, max_points=max_points)

    source_val: DataSource = active_source  # type: ignore[assignment]
    return SensorHistoryResponse(
        sensor_id=sensor.sensor_id,
        unit=sensor.unit,
        source=source_val,
        points=points,
    )


@router.post("/ingest/readings")
def ingest_readings_endpoint(
    payload: IngestReadingsRequest,
    db: Session = Depends(get_db_session),
) -> dict[str, object]:
    stored = ingest_sensor_batch(db, payload.readings, source="ingested")
    return {
        "status": "ok",
        "source": "ingested",
        "ingested_count": len(stored),
    }

