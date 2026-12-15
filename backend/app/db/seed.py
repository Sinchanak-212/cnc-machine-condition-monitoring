from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.db.models import AlarmModel, SensorModel, ThresholdModel


SEED_SENSORS = [
    {
        "sensor_id": "air_pressure",
        "name": "Main Air Pressure",
        "subsystem": "pneumatic",
        "kind": "transmitter",
        "signal_type": "4-20mA",
        "unit": "bar",
        "range_min": 0.0,
        "range_max": 10.0,
        "healthy_state": "IN_RANGE",
        "fault_state": None,
        "plc_address_example": "AI0.0",
        "alarm_code": "LOW_AIR_PRESSURE",
        "sort_order": 1,
        "threshold": {
            "comparison": "below",
            "warning_value": 5.2,
            "alarm_value": 4.5,
            "hysteresis": 0.2,
            "on_delay_s": 2.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "hydraulic_oil_level",
        "name": "Hydraulic Oil Level",
        "subsystem": "hydraulic",
        "kind": "transmitter",
        "signal_type": "4-20mA",
        "unit": "%",
        "range_min": 0.0,
        "range_max": 100.0,
        "healthy_state": "IN_RANGE",
        "fault_state": None,
        "plc_address_example": "AI0.1",
        "alarm_code": "HYDRAULIC_OIL_LEVEL_LOW",
        "sort_order": 2,
        "threshold": {
            "comparison": "below",
            "warning_value": 35.0,
            "alarm_value": 20.0,
            "hysteresis": 2.0,
            "on_delay_s": 5.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "hydraulic_pressure",
        "name": "Hydraulic System Pressure",
        "subsystem": "hydraulic",
        "kind": "transmitter",
        "signal_type": "4-20mA",
        "unit": "bar",
        "range_min": 0.0,
        "range_max": 100.0,
        "healthy_state": "IN_RANGE",
        "fault_state": None,
        "plc_address_example": "AI0.2",
        "alarm_code": "HYDRAULIC_PRESSURE_LOW",
        "sort_order": 3,
        "threshold": {
            "comparison": "below",
            "warning_value": 48.0,
            "alarm_value": 38.0,
            "hysteresis": 2.0,
            "on_delay_s": 2.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "lubrication_level",
        "name": "Way Lubrication Level (Float Switch)",
        "subsystem": "lubrication",
        "kind": "switch",
        "signal_type": "float_switch",
        "unit": None,
        "range_min": None,
        "range_max": None,
        "healthy_state": "OK",
        "fault_state": "LOW",
        "plc_address_example": "I0.3",
        "alarm_code": "LUBRICATION_LEVEL_LOW",
        "sort_order": 4,
        "threshold": {
            "comparison": "equals",
            "warning_value": None,
            "alarm_value": 0.0,
            "hysteresis": None,
            "on_delay_s": 3.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "coolant_flow",
        "name": "Coolant Flow Rate",
        "subsystem": "cooling",
        "kind": "transmitter",
        "signal_type": "4-20mA",
        "unit": "L/min",
        "range_min": 0.0,
        "range_max": 30.0,
        "healthy_state": "IN_RANGE",
        "fault_state": None,
        "plc_address_example": "AI0.4",
        "alarm_code": "COOLANT_FLOW_LOW",
        "sort_order": 5,
        "threshold": {
            "comparison": "below",
            "warning_value": 10.0,
            "alarm_value": 6.0,
            "hysteresis": 0.5,
            "on_delay_s": 3.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "spindle_temp",
        "name": "Spindle Bearing Temperature",
        "subsystem": "spindle",
        "kind": "transmitter",
        "signal_type": "PT100",
        "unit": "degC",
        "range_min": 0.0,
        "range_max": 120.0,
        "healthy_state": "IN_RANGE",
        "fault_state": None,
        "plc_address_example": "AI0.5",
        "alarm_code": "SPINDLE_TEMPERATURE_HIGH",
        "sort_order": 6,
        "threshold": {
            "comparison": "above",
            "warning_value": 58.0,
            "alarm_value": 72.0,
            "hysteresis": 2.0,
            "on_delay_s": 5.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "atc_proximity",
        "name": "ATC Arm Home Proximity",
        "subsystem": "motion_atc",
        "kind": "switch",
        "signal_type": "24VDC_PNP",
        "unit": None,
        "range_min": None,
        "range_max": None,
        "healthy_state": "REACHED",
        "fault_state": "NOT REACHED",
        "plc_address_example": "I1.0",
        "alarm_code": "ATC_POSITION_NOT_REACHED",
        "sort_order": 7,
        "threshold": {
            "comparison": "equals",
            "warning_value": None,
            "alarm_value": 0.0,
            "hysteresis": None,
            "on_delay_s": 1.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "limit_switch",
        "name": "Axis Overtravel Limit Switch",
        "subsystem": "motion_atc",
        "kind": "switch",
        "signal_type": "24VDC_NC",
        "unit": None,
        "range_min": None,
        "range_max": None,
        "healthy_state": "OK",
        "fault_state": "TRIGGERED",
        "plc_address_example": "I1.1",
        "alarm_code": None,
        "sort_order": 8,
        "threshold": {
            "comparison": "equals",
            "warning_value": None,
            "alarm_value": 0.0,
            "hysteresis": None,
            "on_delay_s": 0.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "tool_clamp",
        "name": "Spindle Tool Clamp Confirmation",
        "subsystem": "motion_atc",
        "kind": "switch",
        "signal_type": "24VDC_PNP",
        "unit": None,
        "range_min": None,
        "range_max": None,
        "healthy_state": "CONFIRMED",
        "fault_state": "UNCONFIRMED",
        "plc_address_example": "I1.2",
        "alarm_code": "TOOL_CLAMP_NOT_CONFIRMED",
        "sort_order": 9,
        "threshold": {
            "comparison": "equals",
            "warning_value": None,
            "alarm_value": 0.0,
            "hysteresis": None,
            "on_delay_s": 1.0,
            "is_example": True,
        },
    },
    {
        "sensor_id": "safety_door",
        "name": "Operator Safety Door Interlock",
        "subsystem": "safety",
        "kind": "switch",
        "signal_type": "24VDC_DUAL_CH",
        "unit": None,
        "range_min": None,
        "range_max": None,
        "healthy_state": "CLOSED",
        "fault_state": "OPEN",
        "plc_address_example": "I2.0",
        "alarm_code": "SAFETY_DOOR_OPEN",
        "sort_order": 10,
        "threshold": {
            "comparison": "equals",
            "warning_value": None,
            "alarm_value": 0.0,
            "hysteresis": None,
            "on_delay_s": 0.0,
            "is_example": True,
        },
    },
]


def seed_database(session: Session) -> None:
    """Idempotently seed static sensor definitions, thresholds, and a demo alarm.

    Never seeds fabricated sensor readings or ML predictions.
    """
    now = datetime.now(timezone.utc)
    for item in SEED_SENSORS:
        sensor = session.get(SensorModel, item["sensor_id"])
        if sensor is None:
            sensor = SensorModel(
                sensor_id=item["sensor_id"],
                name=item["name"],
                subsystem=item["subsystem"],
                kind=item["kind"],
                signal_type=item["signal_type"],
                unit=item["unit"],
                range_min=item["range_min"],
                range_max=item["range_max"],
                healthy_state=item["healthy_state"],
                fault_state=item["fault_state"],
                plc_address_example=item["plc_address_example"],
                alarm_code=item["alarm_code"],
                sort_order=item["sort_order"],
            )
            session.add(sensor)

        threshold = session.get(ThresholdModel, item["sensor_id"])
        if threshold is None:
            th = item["threshold"]
            threshold = ThresholdModel(
                sensor_id=item["sensor_id"],
                comparison=th["comparison"],
                warning_value=th["warning_value"],
                alarm_value=th["alarm_value"],
                hysteresis=th["hysteresis"],
                on_delay_s=th["on_delay_s"],
                is_example=th["is_example"],
                updated_at=now,
                updated_by="system-example",
            )
            session.add(threshold)

    session.flush()

    demo_alarm = session.get(AlarmModel, "demo-high-spindle-vibration")
    if demo_alarm is None:
        session.add(
            AlarmModel(
                alarm_id="demo-high-spindle-vibration",
                alarm_number="DEMO-001",
                code="DEMO_HIGH_SPINDLE_VIBRATION",
                description="Demonstration alarm illustrating an abnormal vibration condition.",
                severity="alarm",
                sensor_id="spindle_temp",
                measured_value=None,
                measured_is_numeric=False,
                threshold_value=None,
                threshold_is_numeric=False,
                unit=None,
                comparison=None,
                triggered_at=now,
                cleared_at=None,
                condition_present=True,
                acknowledged=False,
                reset=False,
                functions_affected_example=None,
                threshold_is_example=False,
                source="simulated",
            )
        )
    elif (
        demo_alarm.code == "DEMO_HIGH_SPINDLE_VIBRATION"
        and demo_alarm.sensor_id == "air_pressure"
    ):
        demo_alarm.description = (
            "Demonstration alarm illustrating an abnormal vibration condition."
        )
        demo_alarm.severity = "alarm"
        demo_alarm.sensor_id = "spindle_temp"
        demo_alarm.measured_value = None
        demo_alarm.measured_is_numeric = False
        demo_alarm.threshold_value = None
        demo_alarm.threshold_is_numeric = False
        demo_alarm.unit = None
        demo_alarm.comparison = None
        demo_alarm.source = "simulated"
        demo_alarm.functions_affected_example = None
        demo_alarm.threshold_is_example = False
        if not demo_alarm.reset:
            demo_alarm.condition_present = True
            demo_alarm.cleared_at = None

    session.commit()

