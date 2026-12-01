from __future__ import annotations

from datetime import datetime, timezone
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AlarmModel,
    AlarmStateTrackerModel,
    EventModel,
    SensorModel,
    ThresholdModel,
)
from app.errors import ApiError
from app.schemas.alarms import AlarmOut

ALARM_CATALOG: dict[str, dict[str, Any]] = {
    "LOW_AIR_PRESSURE": {
        "alarm_number": "ALM-1001",
        "description": "LOW AIR PRESSURE",
        "severity": "alarm",
        "functions_affected_example": (
            "ATC pneumatic actuation, spindle air purge, pneumatic chuck/clamp "
            "(example, configurable, not machine-specific)"
        ),
    },
    "HYDRAULIC_OIL_LEVEL_LOW": {
        "alarm_number": "ALM-1002",
        "description": "HYDRAULIC OIL LEVEL LOW",
        "severity": "warning",
        "functions_affected_example": (
            "Hydraulic power pack reserve, pump suction safety "
            "(example, configurable, not machine-specific)"
        ),
    },
    "HYDRAULIC_PRESSURE_LOW": {
        "alarm_number": "ALM-1003",
        "description": "HYDRAULIC PRESSURE LOW",
        "severity": "alarm",
        "functions_affected_example": (
            "Tool clamping cylinder, hydraulic counterbalance, workholding fixture "
            "(example, configurable, not machine-specific)"
        ),
    },
    "LUBRICATION_LEVEL_LOW": {
        "alarm_number": "ALM-1004",
        "description": "LUBRICATION LEVEL LOW",
        "severity": "warning",
        "functions_affected_example": (
            "Linear guideways and ballscrew lubrication cycle "
            "(example, configurable, not machine-specific)"
        ),
    },
    "COOLANT_FLOW_LOW": {
        "alarm_number": "ALM-1005",
        "description": "COOLANT FLOW LOW",
        "severity": "alarm",
        "functions_affected_example": (
            "Spindle/cutting zone cooling and chip flushing "
            "(example, configurable, not machine-specific)"
        ),
    },
    "SPINDLE_TEMPERATURE_HIGH": {
        "alarm_number": "ALM-1006",
        "description": "SPINDLE TEMPERATURE HIGH",
        "severity": "alarm",
        "functions_affected_example": (
            "Spindle rotation inhibit / thermal growth protection "
            "(example, configurable, not machine-specific)"
        ),
    },
    "ATC_POSITION_NOT_REACHED": {
        "alarm_number": "ALM-1007",
        "description": "ATC POSITION NOT REACHED",
        "severity": "alarm",
        "functions_affected_example": (
            "Automatic tool changer sequence and spindle orientation "
            "(example, configurable, not machine-specific)"
        ),
    },
    "TOOL_CLAMP_NOT_CONFIRMED": {
        "alarm_number": "ALM-1008",
        "description": "TOOL CLAMP NOT CONFIRMED",
        "severity": "alarm",
        "functions_affected_example": (
            "Spindle start interlock and drawbar lock verification "
            "(example, configurable, not machine-specific)"
        ),
    },
    "SAFETY_DOOR_OPEN": {
        "alarm_number": "ALM-1009",
        "description": "SAFETY DOOR OPEN",
        "severity": "alarm",
        "functions_affected_example": (
            "Cycle start and high-speed spindle/axis motion interlock "
            "(example, configurable, not machine-specific)"
        ),
    },
}


def _parse_stored_value(raw: str | None, is_numeric: bool) -> float | str | None:
    if raw is None:
        return None
    if is_numeric:
        try:
            return float(raw)
        except ValueError:
            return raw
    return raw


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def alarm_model_to_out(alarm: AlarmModel) -> AlarmOut:
    can_acknowledge = (not alarm.reset) and (not alarm.acknowledged)
    if alarm.reset:
        can_reset = False
        reset_blocked_reason = None
    elif alarm.condition_present:
        can_reset = False
        reset_blocked_reason = (
            "Fault condition is still present. Correct condition before resetting."
        )
    elif not alarm.acknowledged:
        can_reset = False
        reset_blocked_reason = "Alarm must be acknowledged before reset."
    else:
        can_reset = True
        reset_blocked_reason = None

    triggered_at = _ensure_utc(alarm.triggered_at)
    cleared_at = _ensure_utc(alarm.cleared_at)
    acknowledged_at = _ensure_utc(alarm.acknowledged_at)
    reset_at = _ensure_utc(alarm.reset_at)

    return AlarmOut(
        alarm_id=alarm.alarm_id,
        alarm_number=alarm.alarm_number,
        code=alarm.code,
        description=alarm.description,
        severity="alarm" if alarm.severity == "alarm" else "warning",
        sensor_id=alarm.sensor_id,
        measured_value=_parse_stored_value(alarm.measured_value, alarm.measured_is_numeric),
        threshold_value=_parse_stored_value(alarm.threshold_value, alarm.threshold_is_numeric),
        unit=alarm.unit,
        comparison=alarm.comparison,
        triggered_at=triggered_at.isoformat() if triggered_at else "",
        cleared_at=cleared_at.isoformat() if cleared_at else None,
        condition_present=alarm.condition_present,
        acknowledged=alarm.acknowledged,
        acknowledged_at=acknowledged_at.isoformat() if acknowledged_at else None,
        acknowledged_by=alarm.acknowledged_by,
        acknowledge_note=alarm.acknowledge_note,
        reset=alarm.reset,
        reset_at=reset_at.isoformat() if reset_at else None,
        reset_by=alarm.reset_by,
        reset_note=alarm.reset_note,
        can_acknowledge=can_acknowledge,
        can_reset=can_reset,
        reset_blocked_reason=reset_blocked_reason,
        functions_affected_example=alarm.functions_affected_example,
        threshold_is_example=alarm.threshold_is_example,
        source=alarm.source,  # type: ignore[arg-type]
    )


def record_event(
    session: Session,
    event_type: str,
    message: str,
    source: str,
    ref_id: str | None = None,
    ts: datetime | None = None,
) -> EventModel:
    evt = EventModel(
        id=f"evt-{uuid.uuid4().hex[:12]}",
        ts=_ensure_utc(ts) or datetime.now(timezone.utc),
        type=event_type,
        message=message,
        ref_id=ref_id,
        source=source,
    )
    session.add(evt)
    return evt


def classify_sensor_reading(
    sensor: SensorModel,
    threshold: ThresholdModel | None,
    value: float | None,
    quality: str,
    currently_active_severity: str | None = None,
) -> str:
    """Evaluate a reading against configured thresholds with hysteresis."""
    if quality == "bad" or value is None:
        return "no_data"

    if threshold is None:
        return "normal"

    if sensor.kind == "switch" or threshold.comparison == "equals":
        alarm_val = 0.0 if threshold.alarm_value is None else threshold.alarm_value
        if float(value) == float(alarm_val):
            # Float switch (lubrication_level) is warning; interlock/safety switches are alarm
            if sensor.alarm_code and sensor.alarm_code in ALARM_CATALOG:
                return str(ALARM_CATALOG[sensor.alarm_code]["severity"])
            return "alarm"
        return "normal"

    hyst = float(threshold.hysteresis or 0.0)
    warn = threshold.warning_value
    alarm = threshold.alarm_value

    if threshold.comparison == "below":
        if alarm is not None:
            clear_limit = alarm + hyst if currently_active_severity == "alarm" else alarm
            if value < clear_limit:
                return "alarm"
        if warn is not None:
            clear_limit = warn + hyst if currently_active_severity in {"warning", "alarm"} else warn
            if value < clear_limit:
                return "warning"
        return "normal"

    if threshold.comparison == "above":
        if alarm is not None:
            clear_limit = alarm - hyst if currently_active_severity == "alarm" else alarm
            if value > clear_limit:
                return "alarm"
        if warn is not None:
            clear_limit = warn - hyst if currently_active_severity in {"warning", "alarm"} else warn
            if value > clear_limit:
                return "warning"
        return "normal"

    return "normal"


def _update_alarm_reading(
    alarm: AlarmModel,
    sensor: SensorModel,
    threshold: ThresholdModel | None,
    value: float | None,
    display_state: str,
    severity: str,
    source: str,
) -> None:
    if sensor.kind == "switch":
        measured_value = display_state
        measured_is_numeric = False
        threshold_value = sensor.healthy_state or "OK"
        threshold_is_numeric = False
    else:
        numeric_limit = (
            threshold.alarm_value
            if severity == "alarm" and threshold
            else (threshold.warning_value if threshold else None)
        )
        measured_value = str(value) if value is not None else None
        measured_is_numeric = value is not None
        threshold_value = str(numeric_limit) if numeric_limit is not None else None
        threshold_is_numeric = numeric_limit is not None

    alarm.severity = severity
    alarm.measured_value = measured_value
    alarm.measured_is_numeric = measured_is_numeric
    alarm.threshold_value = threshold_value
    alarm.threshold_is_numeric = threshold_is_numeric
    alarm.unit = sensor.unit
    alarm.comparison = threshold.comparison if threshold else None
    alarm.threshold_is_example = threshold.is_example if threshold else True
    alarm.source = source


def evaluate_alarm_lifecycle(
    session: Session,
    sensor: SensorModel,
    threshold: ThresholdModel | None,
    value: float | None,
    display_state: str,
    status: str,
    ts: datetime,
    source: str,
) -> None:
    """Update alarm state tracker and open/update/clear alarm records."""
    if not sensor.alarm_code or sensor.alarm_code not in ALARM_CATALOG:
        return

    ts_utc = _ensure_utc(ts) or datetime.now(timezone.utc)
    meta = ALARM_CATALOG[sensor.alarm_code]

    active_alarm = session.execute(
        select(AlarmModel).where(
            AlarmModel.code == sensor.alarm_code,
            AlarmModel.reset.is_(False),
            AlarmModel.condition_present.is_(True),
        )
    ).scalar_one_or_none()

    tracker = session.get(AlarmStateTrackerModel, sensor.sensor_id)
    if tracker is None:
        tracker = AlarmStateTrackerModel(sensor_id=sensor.sensor_id)
        session.add(tracker)

    if status not in {"warning", "alarm"}:
        # Condition cleared (or no_data does not trigger new fault, only clears pending timer)
        tracker.pending_severity = None
        tracker.pending_since = None
        tracker.last_evaluated_at = ts_utc

        if status == "normal" and active_alarm is not None and active_alarm.condition_present:
            active_alarm.condition_present = False
            active_alarm.cleared_at = ts_utc
            record_event(
                session,
                event_type="info",
                message=f"{active_alarm.description} condition cleared ({display_state})",
                source=source,
                ref_id=active_alarm.alarm_id,
                ts=ts_utc,
            )
        return

    effective_severity = status
    on_delay_s = float(threshold.on_delay_s or 0.0) if threshold else 0.0

    if active_alarm is not None and active_alarm.condition_present:
        if effective_severity != "alarm" or active_alarm.severity == "alarm":
            previous_severity = active_alarm.severity
            _update_alarm_reading(
                active_alarm,
                sensor,
                threshold,
                value,
                display_state,
                effective_severity,
                source,
            )
            tracker.pending_severity = None
            tracker.pending_since = None
            tracker.last_evaluated_at = ts_utc
            if previous_severity != effective_severity:
                record_event(
                    session,
                    event_type="info",
                    message=(
                        f"{meta['description']} severity changed from "
                        f"{previous_severity} to {effective_severity} ({display_state})"
                    ),
                    source=source,
                    ref_id=active_alarm.alarm_id,
                    ts=ts_utc,
                )
            return

    if (
        tracker.pending_since is None
        or tracker.pending_severity != effective_severity
    ):
        tracker.pending_severity = effective_severity
        tracker.pending_since = ts_utc
        tracker.last_evaluated_at = ts_utc
    else:
        tracker.last_evaluated_at = ts_utc

    elapsed = (ts_utc - (_ensure_utc(tracker.pending_since) or ts_utc)).total_seconds()
    if elapsed < on_delay_s:
        return

    if active_alarm is not None:
        previous_severity = active_alarm.severity
        _update_alarm_reading(
            active_alarm,
            sensor,
            threshold,
            value,
            display_state,
            effective_severity,
            source,
        )
        tracker.pending_severity = None
        tracker.pending_since = None
        tracker.last_evaluated_at = ts_utc
        record_event(
            session,
            event_type="alarm",
            message=(
                f"{meta['description']} escalated from {previous_severity} "
                f"to {effective_severity} ({display_state})"
            ),
            source=source,
            ref_id=active_alarm.alarm_id,
            ts=ts_utc,
        )
        return

    if sensor.kind == "switch":
        measured_value = display_state
        measured_is_numeric = False
        threshold_value = sensor.healthy_state or "OK"
        threshold_is_numeric = False
    else:
        numeric_limit = (
            threshold.alarm_value
            if effective_severity == "alarm" and threshold
            else (threshold.warning_value if threshold else None)
        )
        measured_value = str(value) if value is not None else None
        measured_is_numeric = value is not None
        threshold_value = str(numeric_limit) if numeric_limit is not None else None
        threshold_is_numeric = numeric_limit is not None

    new_alarm = AlarmModel(
        alarm_id=f"alm-{uuid.uuid4().hex[:12]}",
        alarm_number=meta["alarm_number"],
        description=meta["description"],
        code=sensor.alarm_code,
        severity=effective_severity,
        sensor_id=sensor.sensor_id,
        measured_value=measured_value,
        measured_is_numeric=measured_is_numeric,
        threshold_value=threshold_value,
        threshold_is_numeric=threshold_is_numeric,
        unit=sensor.unit,
        comparison=threshold.comparison if threshold else None,
        triggered_at=ts_utc,
        cleared_at=None,
        condition_present=True,
        acknowledged=False,
        reset=False,
        functions_affected_example=meta["functions_affected_example"],
        threshold_is_example=threshold.is_example if threshold else True,
        source=source,
    )
    session.add(new_alarm)
    tracker.pending_severity = None
    tracker.pending_since = None
    tracker.last_evaluated_at = ts_utc
    record_event(
        session,
        event_type="warning" if effective_severity == "warning" else "alarm",
        message=f"{meta['description']} triggered ({display_state})",
        source=source,
        ref_id=new_alarm.alarm_id,
        ts=ts_utc,
    )


def acknowledge_alarm_record(
    session: Session,
    alarm_id: str,
    actor: str,
    note: str | None = None,
) -> AlarmOut:
    alarm = session.get(AlarmModel, alarm_id)
    if alarm is None:
        raise ApiError(
            status_code=404,
            code="ALARM_NOT_FOUND",
            message=f"Alarm '{alarm_id}' was not found.",
        )
    if alarm.reset:
        raise ApiError(
            status_code=409,
            code="ALARM_ALREADY_RESET",
            message="Cannot acknowledge an alarm that has already been reset.",
        )

    now = datetime.now(timezone.utc)
    if not alarm.acknowledged:
        alarm.acknowledged = True
        alarm.acknowledged_at = now
        alarm.acknowledged_by = actor
        alarm.acknowledge_note = note
        record_event(
            session,
            event_type="ack",
            message=f"{alarm.description} acknowledged by {actor}",
            source=alarm.source,
            ref_id=alarm.alarm_id,
            ts=now,
        )
        session.commit()
        session.refresh(alarm)

    return alarm_model_to_out(alarm)


def reset_alarm_record(
    session: Session,
    alarm_id: str,
    actor: str,
    note: str | None = None,
) -> AlarmOut:
    alarm = session.get(AlarmModel, alarm_id)
    if alarm is None:
        raise ApiError(
            status_code=404,
            code="ALARM_NOT_FOUND",
            message=f"Alarm '{alarm_id}' was not found.",
        )
    if alarm.reset:
        raise ApiError(
            status_code=409,
            code="ALARM_ALREADY_RESET",
            message="Alarm record has already been reset.",
        )
    if alarm.condition_present:
        raise ApiError(
            status_code=409,
            code="ALARM_CONDITION_ACTIVE",
            message=(
                "Cannot reset alarm while the underlying fault condition is still present."
            ),
        )
    if not alarm.acknowledged:
        raise ApiError(
            status_code=409,
            code="ALARM_NOT_ACKNOWLEDGED",
            message="Alarm must be acknowledged before it can be reset.",
        )

    now = datetime.now(timezone.utc)
    alarm.reset = True
    alarm.reset_at = now
    alarm.reset_by = actor
    alarm.reset_note = note
    record_event(
        session,
        event_type="reset",
        message=f"{alarm.description} record reset by {actor}",
        source=alarm.source,
        ref_id=alarm.alarm_id,
        ts=now,
    )
    session.commit()
    session.refresh(alarm)
    return alarm_model_to_out(alarm)

