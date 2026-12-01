from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import asc, select
from sqlalchemy.orm import Session

from app.db.models import AlarmModel, SensorModel
from app.routers.health import get_db_session
from app.routers.sensors import _resolve_active_source
from app.schemas.common import SensorStatus
from app.schemas.sensors import (
    DiscreteSignalStatusOut,
    MachineStatusCountsOut,
    MachineStatusResponse,
    SubsystemStatusOut,
)
from app.services.alarm_engine import alarm_model_to_out
from app.services.ingestion import get_latest_reading_for_sensor

router = APIRouter(tags=["machine"])

SUBSYSTEM_ORDER = [
    ("pneumatic", "Pneumatic"),
    ("hydraulic", "Hydraulic"),
    ("lubrication", "Lubrication"),
    ("cooling", "Cooling"),
    ("spindle", "Spindle"),
    ("motion_atc", "Motion / ATC"),
    ("safety", "Safety"),
]

STATUS_RANK: dict[str, int] = {
    "no_data": 0,
    "normal": 1,
    "warning": 2,
    "alarm": 3,
}


@router.get("/machine/status", response_model=MachineStatusResponse)
def get_machine_status(
    request: Request,
    db: Session = Depends(get_db_session),
) -> MachineStatusResponse:
    settings = request.app.state.settings
    now = datetime.now(timezone.utc)
    active_source = _resolve_active_source(request, db)

    sensors = db.execute(
        select(SensorModel).order_by(asc(SensorModel.sort_order))
    ).scalars().all()

    sensor_statuses: dict[str, SensorStatus] = {}
    discrete_signals: list[DiscreteSignalStatusOut] = []

    for s in sensors:
        latest = (
            get_latest_reading_for_sensor(db, s.sensor_id, active_source)
            if active_source is not None
            else None
        )
        status: SensorStatus = latest.status if latest is not None else "no_data"  # type: ignore[assignment]
        sensor_statuses[s.sensor_id] = status

        if s.kind == "switch":
            raw_bit = (
                1
                if (latest is not None and latest.value == 1.0)
                else (0 if (latest is not None and latest.value == 0.0) else None)
            )
            discrete_signals.append(
                DiscreteSignalStatusOut(
                    sensor_id=s.sensor_id,
                    name=s.name,
                    plc_address_example=s.plc_address_example or "I0.0",
                    raw_bit=raw_bit,  # type: ignore[arg-type]
                    healthy_state=s.healthy_state or "OK",
                    interpreted_state=latest.display_state if latest is not None else "NO DATA",
                    status=status,
                )
            )

    subsystems: list[SubsystemStatusOut] = []
    overall: SensorStatus = "no_data"

    for key, label in SUBSYSTEM_ORDER:
        group_ids = [s.sensor_id for s in sensors if s.subsystem == key]
        sub_status: SensorStatus = "no_data"
        for sid in group_ids:
            st = sensor_statuses.get(sid, "no_data")
            if STATUS_RANK[st] > STATUS_RANK[sub_status]:
                sub_status = st
        if STATUS_RANK[sub_status] > STATUS_RANK[overall]:
            overall = sub_status
        subsystems.append(
            SubsystemStatusOut(
                key=key,
                label=label,
                status=sub_status,
                sensor_ids=group_ids,
            )
        )

    unresolved_alarm_rows = db.execute(
        select(AlarmModel).where(AlarmModel.reset.is_(False))
    ).scalars().all()
    unresolved_alarm_outs = [alarm_model_to_out(a) for a in unresolved_alarm_rows]
    alarm_outs = [a for a in unresolved_alarm_outs if a.condition_present]

    active_alarms_count = sum(
        1 for a in alarm_outs if a.severity == "alarm" and a.condition_present
    )
    active_warnings_count = sum(
        1 for a in alarm_outs if a.severity == "warning" and a.condition_present
    )
    unacknowledged_count = sum(
        1 for a in unresolved_alarm_outs if not a.acknowledged
    )
    awaiting_reset_count = sum(1 for a in unresolved_alarm_outs if a.can_reset)

    if active_alarms_count > 0:
        overall = "alarm"
    elif active_warnings_count > 0:
        if STATUS_RANK[overall] < STATUS_RANK["warning"]:
            overall = "warning"

    if active_source == "simulated":
        note = (
            "Demo simulator is enabled. Readings are synthetic simulated values, "
            "not real PLC or CNC machine telemetry."
        )
    elif active_source == "ingested":
        note = (
            "Showing telemetry ingested via API. Threshold alarms are rule-based; "
            "this monitoring prototype does not control a machine or claim direct PLC connectivity."
        )
    else:
        note = (
            "No sensor readings have been ingested yet. Submit readings to POST /api/v1/ingest/readings "
            "or enable the optional demo simulator explicitly."
        )

    return MachineStatusResponse(
        machine_id=settings.machine_id,
        as_of=now.isoformat(),
        data_source=(active_source or "none"),  # type: ignore[arg-type]
        overall=overall,
        counts=MachineStatusCountsOut(
            active_alarms=active_alarms_count,
            active_warnings=active_warnings_count,
            unacknowledged=unacknowledged_count,
            awaiting_reset=awaiting_reset_count,
        ),
        subsystems=subsystems,
        discrete_signals=discrete_signals,
        note=note,
    )

