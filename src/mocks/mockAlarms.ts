import type { Alarm, EventItem } from "@/api/types";
import { ALARM_CODES } from "@/config/alarms";
import type { SimulatorScenarioKey } from "@/config/constants";

interface MockAlarmTemplate {
  scenario: Exclude<SimulatorScenarioKey, "normal" | "multi_fault">;
  alarm_number: string;
  code: string;
  description: string;
  severity: "warning" | "alarm";
  sensor_id: string;
  measured_value: number | string;
  threshold_value: number | string;
  unit: string | null;
  comparison: string;
  functions_affected_example: string;
}

export const MOCK_ALARM_TEMPLATES: MockAlarmTemplate[] = [
  {
    scenario: "low_air_pressure",
    alarm_number: "ALM-1001",
    code: ALARM_CODES.LOW_AIR_PRESSURE,
    description: "LOW AIR PRESSURE",
    severity: "alarm",
    sensor_id: "air_pressure",
    measured_value: 3.8,
    threshold_value: 4.5,
    unit: "bar",
    comparison: "below",
    functions_affected_example:
      "ATC pneumatic actuation, spindle air purge, pneumatic chuck/clamp (example, configurable, not machine-specific)",
  },
  {
    scenario: "low_hydraulic_oil",
    alarm_number: "ALM-1002",
    code: ALARM_CODES.HYDRAULIC_OIL_LEVEL_LOW,
    description: "HYDRAULIC OIL LEVEL LOW",
    severity: "warning",
    sensor_id: "hydraulic_oil_level",
    measured_value: 18.5,
    threshold_value: 20,
    unit: "%",
    comparison: "below",
    functions_affected_example:
      "Hydraulic power pack reserve, pump suction safety (example, configurable, not machine-specific)",
  },
  {
    scenario: "low_hydraulic_pressure",
    alarm_number: "ALM-1003",
    code: ALARM_CODES.HYDRAULIC_PRESSURE_LOW,
    description: "HYDRAULIC PRESSURE LOW",
    severity: "alarm",
    sensor_id: "hydraulic_pressure",
    measured_value: 31.0,
    threshold_value: 38,
    unit: "bar",
    comparison: "below",
    functions_affected_example:
      "Tool clamping cylinder, hydraulic counterbalance, workholding fixture (example, configurable, not machine-specific)",
  },
  {
    scenario: "low_lube",
    alarm_number: "ALM-1004",
    code: ALARM_CODES.LUBRICATION_LEVEL_LOW,
    description: "LUBRICATION LEVEL LOW",
    severity: "warning",
    sensor_id: "lubrication_level",
    measured_value: "LOW",
    threshold_value: "OK",
    unit: null,
    comparison: "equals",
    functions_affected_example:
      "Linear guideways and ballscrew lubrication cycle (example, configurable, not machine-specific)",
  },
  {
    scenario: "low_coolant_flow",
    alarm_number: "ALM-1005",
    code: ALARM_CODES.COOLANT_FLOW_LOW,
    description: "COOLANT FLOW LOW",
    severity: "alarm",
    sensor_id: "coolant_flow",
    measured_value: 3.4,
    threshold_value: 6,
    unit: "L/min",
    comparison: "below",
    functions_affected_example:
      "Spindle/cutting zone cooling and chip flushing (example, configurable, not machine-specific)",
  },
  {
    scenario: "spindle_overtemp",
    alarm_number: "ALM-1006",
    code: ALARM_CODES.SPINDLE_TEMPERATURE_HIGH,
    description: "SPINDLE TEMPERATURE HIGH",
    severity: "alarm",
    sensor_id: "spindle_temp",
    measured_value: 76.4,
    threshold_value: 72,
    unit: "degC",
    comparison: "above",
    functions_affected_example:
      "Spindle rotation inhibit / thermal growth protection (example, configurable, not machine-specific)",
  },
  {
    scenario: "atc_fault",
    alarm_number: "ALM-1007",
    code: ALARM_CODES.ATC_POSITION_NOT_REACHED,
    description: "ATC POSITION NOT REACHED",
    severity: "alarm",
    sensor_id: "atc_proximity",
    measured_value: "NOT REACHED",
    threshold_value: "REACHED",
    unit: null,
    comparison: "equals",
    functions_affected_example:
      "Automatic tool changer sequence and spindle orientation (example, configurable, not machine-specific)",
  },
  {
    scenario: "tool_clamp_fault",
    alarm_number: "ALM-1008",
    code: ALARM_CODES.TOOL_CLAMP_NOT_CONFIRMED,
    description: "TOOL CLAMP NOT CONFIRMED",
    severity: "alarm",
    sensor_id: "tool_clamp",
    measured_value: "UNCONFIRMED",
    threshold_value: "CONFIRMED",
    unit: null,
    comparison: "equals",
    functions_affected_example:
      "Spindle start interlock and drawbar lock verification (example, configurable, not machine-specific)",
  },
  {
    scenario: "door_open",
    alarm_number: "ALM-1009",
    code: ALARM_CODES.SAFETY_DOOR_OPEN,
    description: "SAFETY DOOR OPEN",
    severity: "alarm",
    sensor_id: "safety_door",
    measured_value: "OPEN",
    threshold_value: "CLOSED",
    unit: null,
    comparison: "equals",
    functions_affected_example:
      "Cycle start and high-speed spindle/axis motion interlock (example, configurable, not machine-specific)",
  },
];

export function createInitialMockAlarms(): {
  active: Alarm[];
  history: Alarm[];
  events: EventItem[];
} {
  const now = Date.now();
  const iso = (offsetMs: number) => new Date(now + offsetMs).toISOString();

  const initialActive: Alarm = {
    alarm_id: "alm-mock-active-1",
    alarm_number: "ALM-1001",
    code: ALARM_CODES.LOW_AIR_PRESSURE,
    description: "LOW AIR PRESSURE",
    severity: "alarm",
    sensor_id: "air_pressure",
    measured_value: 3.8,
    threshold_value: 4.5,
    unit: "bar",
    comparison: "below",
    triggered_at: iso(-95_000),
    cleared_at: null,
    condition_present: true,
    acknowledged: false,
    acknowledged_at: null,
    acknowledged_by: null,
    acknowledge_note: null,
    reset: false,
    reset_at: null,
    reset_by: null,
    reset_note: null,
    can_acknowledge: true,
    can_reset: false,
    reset_blocked_reason:
      "Fault condition is still present. Correct condition and acknowledge before reset.",
    functions_affected_example:
      "ATC pneumatic actuation, spindle air purge, pneumatic chuck/clamp (example, configurable, not machine-specific)",
    threshold_is_example: true,
    source: "simulated",
  };

  const history: Alarm[] = [
    {
      alarm_id: "alm-mock-hist-1",
      alarm_number: "ALM-1005",
      code: ALARM_CODES.COOLANT_FLOW_LOW,
      description: "COOLANT FLOW LOW",
      severity: "alarm",
      sensor_id: "coolant_flow",
      measured_value: 4.1,
      threshold_value: 6,
      unit: "L/min",
      comparison: "below",
      triggered_at: iso(-7_200_000),
      cleared_at: iso(-6_900_000),
      condition_present: false,
      acknowledged: true,
      acknowledged_at: iso(-7_100_000),
      acknowledged_by: "operator-1",
      acknowledge_note: "Checked strainer basket and coolant pump priming.",
      reset: true,
      reset_at: iso(-6_850_000),
      reset_by: "operator-1",
      reset_note: "Strainer cleaned; flow restored above 18 L/min.",
      can_acknowledge: false,
      can_reset: false,
      reset_blocked_reason: null,
      functions_affected_example:
        "Spindle/cutting zone cooling and chip flushing (example, configurable, not machine-specific)",
      threshold_is_example: true,
      source: "simulated",
    },
    {
      alarm_id: "alm-mock-hist-2",
      alarm_number: "ALM-1004",
      code: ALARM_CODES.LUBRICATION_LEVEL_LOW,
      description: "LUBRICATION LEVEL LOW",
      severity: "warning",
      sensor_id: "lubrication_level",
      measured_value: "LOW",
      threshold_value: "OK",
      unit: null,
      comparison: "equals",
      triggered_at: iso(-18_000_000),
      cleared_at: iso(-17_400_000),
      condition_present: false,
      acknowledged: true,
      acknowledged_at: iso(-17_800_000),
      acknowledged_by: "maintenance-a",
      acknowledge_note: "Refilling way lube reservoir.",
      reset: true,
      reset_at: iso(-17_350_000),
      reset_by: "maintenance-a",
      reset_note: "Float switch returned to OK.",
      can_acknowledge: false,
      can_reset: false,
      reset_blocked_reason: null,
      functions_affected_example:
        "Linear guideways and ballscrew lubrication cycle (example, configurable, not machine-specific)",
      threshold_is_example: true,
      source: "simulated",
    },
    {
      alarm_id: "alm-mock-hist-3",
      alarm_number: "ALM-1009",
      code: ALARM_CODES.SAFETY_DOOR_OPEN,
      description: "SAFETY DOOR OPEN",
      severity: "alarm",
      sensor_id: "safety_door",
      measured_value: "OPEN",
      threshold_value: "CLOSED",
      unit: null,
      comparison: "equals",
      triggered_at: iso(-36_000_000),
      cleared_at: iso(-35_900_000),
      condition_present: false,
      acknowledged: true,
      acknowledged_at: iso(-35_950_000),
      acknowledged_by: "operator-1",
      acknowledge_note: "Door opened for part inspection.",
      reset: true,
      reset_at: iso(-35_880_000),
      reset_by: "operator-1",
      reset_note: "Door closed and interlock verified.",
      can_acknowledge: false,
      can_reset: false,
      reset_blocked_reason: null,
      functions_affected_example:
        "Cycle start and high-speed spindle/axis motion interlock (example, configurable, not machine-specific)",
      threshold_is_example: true,
      source: "simulated",
    },
  ];

  const events: EventItem[] = [
    {
      id: "evt-mock-1",
      ts: iso(-95_000),
      type: "alarm",
      message: "LOW AIR PRESSURE triggered (3.8 bar < 4.5 bar)",
      ref_id: "alm-mock-active-1",
      source: "simulated",
    },
    {
      id: "evt-mock-2",
      ts: iso(-120_000),
      type: "info",
      message: "Frontend mock simulator initialized (scenario: low_air_pressure)",
      ref_id: null,
      source: "simulated",
    },
    {
      id: "evt-mock-3",
      ts: iso(-6_850_000),
      type: "reset",
      message: "COOLANT FLOW LOW record reset by operator-1",
      ref_id: "alm-mock-hist-1",
      source: "simulated",
    },
    {
      id: "evt-mock-4",
      ts: iso(-7_100_000),
      type: "ack",
      message: "COOLANT FLOW LOW acknowledged by operator-1",
      ref_id: "alm-mock-hist-1",
      source: "simulated",
    },
  ];

  return { active: [initialActive], history, events };
}

