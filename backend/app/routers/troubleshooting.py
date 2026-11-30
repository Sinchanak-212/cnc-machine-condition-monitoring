from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas.alarms import (
    InspectionSuggestionOut,
    SafetyReminderOut,
    TroubleshootingItemOut,
    TroubleshootingResponse,
)

router = APIRouter(tags=["troubleshooting"])

REFERENCE_TEXT = "CNC Machine Sensors - Working Principle & HMI Guide (Industry Reference)"
DISCLAIMER_TEXT = (
    "General troubleshooting guidance only, not machine-specific instructions. "
    "Always follow the CNC builder's maintenance manual and electrical/pneumatic schematics."
)

TROUBLESHOOTING_CATALOG: list[TroubleshootingItemOut] = [
    TroubleshootingItemOut(
        alarm_code="LOW_AIR_PRESSURE",
        title="LOW AIR PRESSURE",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Verify plant compressed air supply valve is fully open and shop manifold pressure is within expected operating range.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Inspect the machine FRL (Filter-Regulator-Lubricator) gauge, regulator setting, and check for clogged filter elements or trapped condensate.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Inspect pneumatic hoses, push-to-connect fittings, and air manifold lines for leaks.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Verify pressure transmitter/switch wiring and 4-20 mA / 24 VDC input signal against electrical drawings.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Isolate pneumatic supply and bleed stored air pressure before disconnecting fittings or filter bowls."),
            SafetyReminderOut(text="Never bypass pneumatic pressure interlocks to force ATC or spindle operation."),
            SafetyReminderOut(text="Troubleshooting of electrical/pneumatic circuits must be performed by qualified personnel only."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="HYDRAULIC_OIL_LEVEL_LOW",
        title="HYDRAULIC OIL LEVEL LOW",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Check the hydraulic reservoir sight glass with the machine in a safe, parked state.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Inspect hydraulic hoses, manifold blocks, and cylinder seals for external oil leaks.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Top up using only the exact hydraulic oil viscosity grade specified in the machine builder's manual.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Inspect the level transmitter or float switch assembly for sticking or wiring faults.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Depressurize hydraulic accumulators and lock out main power before servicing hydraulic tank components."),
            SafetyReminderOut(text="Clean up any spilled hydraulic oil immediately to prevent slip hazards."),
            SafetyReminderOut(text="Do not override level switches or run the hydraulic pump dry."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="HYDRAULIC_PRESSURE_LOW",
        title="HYDRAULIC PRESSURE LOW",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Confirm the hydraulic power unit motor is running and verify hydraulic oil reservoir level.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Compare the mechanical pressure gauge on the hydraulic manifold against the monitored reading.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Inspect suction/return filters for blockage and check relief valve or proportional valve behavior.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Verify pressure sensor calibration and signal integrity at the PLC analog input.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="High-pressure hydraulic fluid injection hazard: never check for leaks with bare hands."),
            SafetyReminderOut(text="Release stored hydraulic accumulator pressure and apply LOTO before opening pressurized lines."),
            SafetyReminderOut(text="Never bypass hydraulic pressure interlocks (clamping/counterbalance safety)."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="LUBRICATION_LEVEL_LOW",
        title="LUBRICATION LEVEL LOW",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Inspect the centralized way lubrication reservoir tank level visually.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Refill reservoir with the builder-specified slideway lubricant grade (avoid mixing incompatible oils).",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Verify float switch movement and inspect lube distribution lines for broken tubing or blocked metering orifices.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Isolate machine motion before reaching near linear guideways or lubrication manifolds."),
            SafetyReminderOut(text="Do not tape or jumper a float switch to clear a lubrication alarm; running dry damages ballscrews and ways."),
            SafetyReminderOut(text="Qualified personnel only for pump/electrical servicing."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="COOLANT_FLOW_LOW",
        title="COOLANT FLOW LOW",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Check coolant sump tank level and inspect suction strainers/chip baskets for swarf blockage.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Verify manual shutoff valves along the coolant delivery manifold are open.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Check coolant pump rotation, motor overload trip, and inline filter differential pressure.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Inspect flow sensor for chip fouling or verify 4-20 mA signal at PLC input.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Lock out pump power before clearing debris from strainers, impellers, or inline flow sensors."),
            SafetyReminderOut(text="Wear eye and skin protection when handling industrial metalworking coolants."),
            SafetyReminderOut(text="Do not bypass coolant flow interlocks during heavy cutting or spindle cooling cycles."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="SPINDLE_TEMPERATURE_HIGH",
        title="SPINDLE TEMPERATURE HIGH",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Allow spindle to idle/cool down according to builder procedure and verify spindle chiller unit power and setpoint.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Inspect spindle chiller air condenser fins for dust buildup and verify chiller coolant level and flow.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Review recent cutting load, spindle RPM, and check for abnormal bearing noise or vibration.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Test PT100/RTD sensor resistance and transmitter scaling per electrical documentation.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Hot surface hazard around spindle nose and chiller lines; allow thermal stabilization before contact."),
            SafetyReminderOut(text="Do not force spindle rotation when thermal protection is active; bearing seizure risk."),
            SafetyReminderOut(text="Qualified personnel only for chiller refrigeration or electrical RTD diagnostics."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="ATC_POSITION_NOT_REACHED",
        title="ATC POSITION NOT REACHED",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Visually inspect the tool changer magazine and swing arm from outside the safety enclosure for jammed pockets or chip obstruction.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Verify main air pressure and hydraulic pressure are within specification for ATC actuation.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Inspect the ATC home proximity sensor LED, sensing gap, and bracket alignment.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Follow builder's authorized ATC manual recovery procedure if the arm stopped mid-cycle.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="Never enter the ATC swing envelope while air, hydraulic, or servo power is enabled."),
            SafetyReminderOut(text="Stored mechanical/pneumatic energy can cause sudden arm movement; apply LOTO before manual intervention."),
            SafetyReminderOut(text="Never bypass proximity sensors or safety door interlocks during ATC recovery."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="TOOL_CLAMP_NOT_CONFIRMED",
        title="TOOL CLAMP NOT CONFIRMED",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Check whether a tool holder is properly seated in the spindle taper without chips or debris on the taper or pull stud.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Verify pneumatic/hydraulic pressure supplying the spindle drawbar release/clamp mechanism.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Inspect drawbar clamp confirmation proximity switches and sensor LED indicators.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=4,
                text="Measure drawbar clamping force using a calibrated spindle force gauge if mechanical wear is suspected.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="CRITICAL HAZARD: An unconfirmed tool clamp can eject a tool holder at high speed if the spindle rotates."),
            SafetyReminderOut(text="NEVER bypass tool clamp confirmation interlocks or start the spindle without verified clamping."),
            SafetyReminderOut(text="Support heavy tool holders before releasing drawbar clamp; qualified personnel only."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
    TroubleshootingItemOut(
        alarm_code="SAFETY_DOOR_OPEN",
        title="SAFETY DOOR OPEN",
        inspection_suggestions=[
            InspectionSuggestionOut(
                order=1,
                text="Confirm the operator enclosure door is fully closed and latched without chip buildup in the door track.",
                requires_qualified_personnel=False,
            ),
            InspectionSuggestionOut(
                order=2,
                text="Inspect the safety interlock actuator key and switch housing for mechanical misalignment or damage.",
                requires_qualified_personnel=True,
            ),
            InspectionSuggestionOut(
                order=3,
                text="Verify dual-channel safety relay status and PLC input diagnostics per machine electrical schematics.",
                requires_qualified_personnel=True,
            ),
        ],
        safety_reminders=[
            SafetyReminderOut(text="NEVER defeat, tape, remove, or bypass safety door interlock switches or keys."),
            SafetyReminderOut(text="Verify safe machine stop state before opening the enclosure."),
            SafetyReminderOut(text="Only qualified safety/maintenance personnel may adjust or replace safety interlock hardware."),
        ],
        disclaimer=DISCLAIMER_TEXT,
        reference=REFERENCE_TEXT,
    ),
]


@router.get("/troubleshooting", response_model=TroubleshootingResponse)
def get_troubleshooting(
    alarm_code: str | None = Query(default=None),
) -> TroubleshootingResponse:
    items = (
        [t for t in TROUBLESHOOTING_CATALOG if t.alarm_code == alarm_code]
        if alarm_code
        else TROUBLESHOOTING_CATALOG
    )
    return TroubleshootingResponse(items=items)

