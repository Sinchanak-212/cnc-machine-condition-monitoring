from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.db.models import SensorModel, ThresholdModel
from app.errors import ApiError
from app.routers.health import get_db_session
from app.schemas.sensors import (
    ThresholdItemOut,
    ThresholdsResponse,
    ThresholdUpdateIn,
)
from app.services.alarm_engine import record_event

router = APIRouter(tags=["thresholds"])


def _to_threshold_out(sensor: SensorModel, th: ThresholdModel) -> ThresholdItemOut:
    updated_at = (
        th.updated_at.replace(tzinfo=timezone.utc).isoformat()
        if th.updated_at and th.updated_at.tzinfo is None
        else (th.updated_at.astimezone(timezone.utc).isoformat() if th.updated_at else None)
    )
    return ThresholdItemOut(
        sensor_id=sensor.sensor_id,
        name=sensor.name,
        subsystem=sensor.subsystem,
        kind=sensor.kind,  # type: ignore[arg-type]
        unit=sensor.unit,
        comparison=th.comparison,  # type: ignore[arg-type]
        warning_value=th.warning_value,
        alarm_value=th.alarm_value,
        hysteresis=th.hysteresis,
        on_delay_s=th.on_delay_s,
        is_example=th.is_example,
        updated_at=updated_at,
        updated_by=th.updated_by,
    )


@router.get("/thresholds", response_model=ThresholdsResponse)
def list_thresholds(db: Session = Depends(get_db_session)) -> ThresholdsResponse:
    rows = db.execute(
        select(SensorModel, ThresholdModel)
        .join(ThresholdModel, SensorModel.sensor_id == ThresholdModel.sensor_id)
        .order_by(asc(SensorModel.sort_order))
    ).all()
    return ThresholdsResponse(
        items=[_to_threshold_out(sensor, th) for sensor, th in rows]
    )


@router.put("/thresholds/{sensor_id}", response_model=ThresholdItemOut)
def update_threshold(
    sensor_id: str,
    payload: ThresholdUpdateIn,
    db: Session = Depends(get_db_session),
) -> ThresholdItemOut:
    sensor = db.get(SensorModel, sensor_id)
    th = db.get(ThresholdModel, sensor_id)
    if sensor is None or th is None:
        raise ApiError(
            status_code=404,
            code="SENSOR_NOT_FOUND",
            message=f"Sensor '{sensor_id}' not found.",
        )

    if sensor.kind == "switch":
        raise ApiError(
            status_code=422,
            code="SWITCH_THRESHOLD_NOT_EDITABLE",
            message="Digital switch thresholds cannot be edited as analog limits.",
        )

    if payload.warning_value is not None and payload.alarm_value is not None:
        if th.comparison == "below" and not (payload.warning_value > payload.alarm_value):
            raise ApiError(
                status_code=422,
                code="INVALID_THRESHOLD_ORDER",
                message=(
                    "For 'below' comparison, warning_value must be strictly greater "
                    "than alarm_value (warning > alarm)."
                ),
            )
        if th.comparison == "above" and not (payload.warning_value < payload.alarm_value):
            raise ApiError(
                status_code=422,
                code="INVALID_THRESHOLD_ORDER",
                message=(
                    "For 'above' comparison, warning_value must be strictly less "
                    "than alarm_value (warning < alarm)."
                ),
            )

    if payload.hysteresis is not None and payload.hysteresis < 0:
        raise ApiError(
            status_code=422,
            code="INVALID_HYSTERESIS",
            message="Hysteresis must be non-negative.",
        )
    if payload.on_delay_s is not None and payload.on_delay_s < 0:
        raise ApiError(
            status_code=422,
            code="INVALID_ON_DELAY",
            message="On-delay seconds must be non-negative.",
        )

    now = datetime.now(timezone.utc)
    th.warning_value = payload.warning_value
    th.alarm_value = payload.alarm_value
    th.hysteresis = payload.hysteresis
    th.on_delay_s = payload.on_delay_s
    th.is_example = False
    th.updated_at = now
    th.updated_by = payload.updated_by

    record_event(
        session=db,
        event_type="system",
        message=(
            f"Thresholds updated for {sensor.name} by {payload.updated_by} "
            f"(warn={payload.warning_value}, alarm={payload.alarm_value})"
        ),
        source="ingested",
        ref_id=sensor.sensor_id,
        ts=now,
    )
    db.commit()
    db.refresh(th)
    return _to_threshold_out(sensor, th)

