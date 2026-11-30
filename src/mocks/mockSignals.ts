import type {
  SensorCurrentItem,
  SensorMetadata,
  SensorStatus,
  ThresholdItem,
} from "@/api/types";
import type { SimulatorScenarioKey } from "@/config/constants";

export const SYNTHETIC_SIGNAL_LABEL = "Synthetic demo signal";

export const MOCK_MACHINE_ID = "CNC-MILL-DEMO-01";

export const MOCK_SENSOR_METADATA: SensorMetadata[] = [
  {
    sensor_id: "air_pressure",
    name: "Main Air Pressure",
    subsystem: "pneumatic",
    kind: "transmitter",
    signal_type: "4-20mA",
    unit: "bar",
    range_min: 0,
    range_max: 10,
    healthy_state: "IN_RANGE",
    plc_address_example: "AI0.0",
    thresholds: {
      comparison: "below",
      warning_value: 5.2,
      alarm_value: 4.5,
      hysteresis: 0.2,
      on_delay_s: 2,
      is_example: true,
    },
  },
  {
    sensor_id: "hydraulic_oil_level",
    name: "Hydraulic Oil Level",
    subsystem: "hydraulic",
    kind: "transmitter",
    signal_type: "4-20mA",
    unit: "%",
    range_min: 0,
    range_max: 100,
    healthy_state: "IN_RANGE",
    plc_address_example: "AI0.1",
    thresholds: {
      comparison: "below",
      warning_value: 35,
      alarm_value: 20,
      hysteresis: 2,
      on_delay_s: 5,
      is_example: true,
    },
  },
  {
    sensor_id: "hydraulic_pressure",
    name: "Hydraulic System Pressure",
    subsystem: "hydraulic",
    kind: "transmitter",
    signal_type: "4-20mA",
    unit: "bar",
    range_min: 0,
    range_max: 100,
    healthy_state: "IN_RANGE",
    plc_address_example: "AI0.2",
    thresholds: {
      comparison: "below",
      warning_value: 48,
      alarm_value: 38,
      hysteresis: 2,
      on_delay_s: 2,
      is_example: true,
    },
  },
  {
    sensor_id: "lubrication_level",
    name: "Way Lubrication Level (Float Switch)",
    subsystem: "lubrication",
    kind: "switch",
    signal_type: "float_switch",
    unit: null,
    range_min: null,
    range_max: null,
    healthy_state: "OK",
    plc_address_example: "I0.3",
    thresholds: {
      comparison: "equals",
      warning_value: null,
      alarm_value: 0,
      hysteresis: null,
      on_delay_s: 3,
      is_example: true,
    },
  },
  {
    sensor_id: "coolant_flow",
    name: "Coolant Flow Rate",
    subsystem: "cooling",
    kind: "transmitter",
    signal_type: "4-20mA",
    unit: "L/min",
    range_min: 0,
    range_max: 30,
    healthy_state: "IN_RANGE",
    plc_address_example: "AI0.4",
    thresholds: {
      comparison: "below",
      warning_value: 10,
      alarm_value: 6,
      hysteresis: 0.5,
      on_delay_s: 3,
      is_example: true,
    },
  },
  {
    sensor_id: "spindle_temp",
    name: "Spindle Bearing Temperature",
    subsystem: "spindle",
    kind: "transmitter",
    signal_type: "PT100",
    unit: "degC",
    range_min: 0,
    range_max: 120,
    healthy_state: "IN_RANGE",
    plc_address_example: "AI0.5",
    thresholds: {
      comparison: "above",
      warning_value: 58,
      alarm_value: 72,
      hysteresis: 2,
      on_delay_s: 5,
      is_example: true,
    },
  },
  {
    sensor_id: "atc_proximity",
    name: "ATC Arm Home Proximity",
    subsystem: "motion_atc",
    kind: "switch",
    signal_type: "24VDC_PNP",
    unit: null,
    range_min: null,
    range_max: null,
    healthy_state: "REACHED",
    plc_address_example: "I1.0",
    thresholds: {
      comparison: "equals",
      warning_value: null,
      alarm_value: 0,
      hysteresis: null,
      on_delay_s: 1,
      is_example: true,
    },
  },
  {
    sensor_id: "limit_switch",
    name: "Axis Overtravel Limit Switch",
    subsystem: "motion_atc",
    kind: "switch",
    signal_type: "24VDC_NC",
    unit: null,
    range_min: null,
    range_max: null,
    healthy_state: "OK",
    plc_address_example: "I1.1",
    thresholds: {
      comparison: "equals",
      warning_value: null,
      alarm_value: 0,
      hysteresis: null,
      on_delay_s: 0,
      is_example: true,
    },
  },
  {
    sensor_id: "tool_clamp",
    name: "Spindle Tool Clamp Confirmation",
    subsystem: "motion_atc",
    kind: "switch",
    signal_type: "24VDC_PNP",
    unit: null,
    range_min: null,
    range_max: null,
    healthy_state: "CONFIRMED",
    plc_address_example: "I1.2",
    thresholds: {
      comparison: "equals",
      warning_value: null,
      alarm_value: 0,
      hysteresis: null,
      on_delay_s: 1,
      is_example: true,
    },
  },
  {
    sensor_id: "safety_door",
    name: "Operator Safety Door Interlock",
    subsystem: "safety",
    kind: "switch",
    signal_type: "24VDC_DUAL_CH",
    unit: null,
    range_min: null,
    range_max: null,
    healthy_state: "CLOSED",
    plc_address_example: "I2.0",
    thresholds: {
      comparison: "equals",
      warning_value: null,
      alarm_value: 0,
      hysteresis: null,
      on_delay_s: 0,
      is_example: true,
    },
  },
];

export const MOCK_THRESHOLDS: ThresholdItem[] = MOCK_SENSOR_METADATA.map((s) => ({
  sensor_id: s.sensor_id,
  name: s.name,
  subsystem: s.subsystem,
  kind: s.kind,
  unit: s.unit ?? null,
  comparison: s.thresholds.comparison,
  warning_value: s.thresholds.warning_value ?? null,
  alarm_value: s.thresholds.alarm_value ?? null,
  hysteresis: s.thresholds.hysteresis ?? null,
  on_delay_s: s.thresholds.on_delay_s ?? null,
  is_example: s.thresholds.is_example,
  updated_at: "2026-11-30T10:00:00Z",
  updated_by: "system-example",
}));

function seededNoise(seed: number, step: number, amplitude: number): number {
  const x = Math.sin(seed * 12.9898 + step * 78.233) * 43758.5453;
  const frac = x - Math.floor(x);
  return (frac - 0.5) * 2 * amplitude;
}

function toFourToTwentyMa(
  value: number,
  rangeMin: number | null | undefined,
  rangeMax: number | null | undefined
): number | null {
  if (rangeMin === null || rangeMin === undefined || rangeMax === null || rangeMax === undefined) {
    return null;
  }
  const span = rangeMax - rangeMin;
  if (span <= 0) return null;
  const clamped = Math.max(rangeMin, Math.min(rangeMax, value));
  return Number((4 + ((clamped - rangeMin) / span) * 16).toFixed(2));
}

function getNominalAndFaultValue(
  sensorId: string,
  scenario: SimulatorScenarioKey,
  tick: number
): { value: number; faultActive: boolean; warningActive?: boolean } {
  const step = Math.floor(tick);
  switch (sensorId) {
    case "air_pressure": {
      const fault = scenario === "low_air_pressure" || scenario === "multi_fault";
      const base = fault ? 3.8 : 6.4;
      return {
        value: Number((base + seededNoise(1, step, 0.08)).toFixed(2)),
        faultActive: fault,
      };
    }
    case "hydraulic_oil_level": {
      const fault = scenario === "low_hydraulic_oil" || scenario === "multi_fault";
      const base = fault ? 18.5 : 76.0;
      return {
        value: Number((base + seededNoise(2, step, 0.4)).toFixed(1)),
        faultActive: fault,
      };
    }
    case "hydraulic_pressure": {
      const fault = scenario === "low_hydraulic_pressure" || scenario === "multi_fault";
      const base = fault ? 31.0 : 64.5;
      return {
        value: Number((base + seededNoise(3, step, 0.7)).toFixed(1)),
        faultActive: fault,
      };
    }
    case "lubrication_level": {
      const fault = scenario === "low_lube" || scenario === "multi_fault";
      return { value: fault ? 0 : 1, faultActive: fault };
    }
    case "coolant_flow": {
      const fault = scenario === "low_coolant_flow" || scenario === "multi_fault";
      const base = fault ? 3.4 : 18.2;
      return {
        value: Number((base + seededNoise(5, step, 0.35)).toFixed(2)),
        faultActive: fault,
      };
    }
    case "spindle_temp": {
      const fault = scenario === "spindle_overtemp" || scenario === "multi_fault";
      const base = fault ? 76.4 : 42.3;
      return {
        value: Number((base + seededNoise(6, step, 0.45)).toFixed(1)),
        faultActive: fault,
      };
    }
    case "atc_proximity": {
      const fault = scenario === "atc_fault" || scenario === "multi_fault";
      return { value: fault ? 0 : 1, faultActive: fault };
    }
    case "limit_switch": {
      return { value: 1, faultActive: false };
    }
    case "tool_clamp": {
      const fault = scenario === "tool_clamp_fault" || scenario === "multi_fault";
      return { value: fault ? 0 : 1, faultActive: fault };
    }
    case "safety_door": {
      const fault = scenario === "door_open" || scenario === "multi_fault";
      return { value: fault ? 0 : 1, faultActive: fault };
    }
    default:
      return { value: 0, faultActive: false };
  }
}

function getSwitchDisplayState(sensorId: string, bit: number): string {
  switch (sensorId) {
    case "lubrication_level":
      return bit === 1 ? "OK" : "LOW";
    case "atc_proximity":
      return bit === 1 ? "REACHED" : "NOT REACHED";
    case "limit_switch":
      return bit === 1 ? "OK" : "TRIGGERED";
    case "tool_clamp":
      return bit === 1 ? "CONFIRMED" : "UNCONFIRMED";
    case "safety_door":
      return bit === 1 ? "CLOSED" : "OPEN";
    default:
      return bit === 1 ? "OK" : "FAULT";
  }
}

export function generateSyntheticCurrentSensors(
  scenario: SimulatorScenarioKey,
  nowMs: number
): SensorCurrentItem[] {
  const tick = nowMs / 2000;
  const timestamp = new Date(nowMs).toISOString();

  return MOCK_SENSOR_METADATA.map((meta) => {
    const { value, faultActive } = getNominalAndFaultValue(
      meta.sensor_id,
      scenario,
      tick
    );

    let status: SensorStatus = "normal";
    if (meta.kind === "switch") {
      status = value === 0 ? (meta.sensor_id === "lubrication_level" ? "warning" : "alarm") : "normal";
    } else if (faultActive) {
      status = meta.sensor_id === "hydraulic_oil_level" ? "warning" : "alarm";
    }

    const displayState =
      meta.kind === "switch"
        ? getSwitchDisplayState(meta.sensor_id, value)
        : `${value}${meta.unit ? ` ${meta.unit}` : ""}`;

    const rawValue =
      meta.signal_type === "4-20mA"
        ? toFourToTwentyMa(value, meta.range_min, meta.range_max)
        : meta.kind === "switch"
        ? value
        : value;

    return {
      sensor_id: meta.sensor_id,
      name: meta.name,
      subsystem: meta.subsystem,
      kind: meta.kind,
      unit: meta.unit ?? null,
      value,
      raw_value: rawValue,
      display_state: displayState,
      status,
      quality: "good",
      timestamp,
      limits: {
        comparison: meta.thresholds.comparison,
        warning_value: meta.thresholds.warning_value ?? null,
        alarm_value: meta.thresholds.alarm_value ?? null,
        is_example: meta.thresholds.is_example,
      },
    };
  });
}

export function generateSyntheticHistoryPoints(
  sensorId: string,
  fromIso: string,
  toIso: string,
  maxPoints: number,
  scenario: SimulatorScenarioKey
): Array<[string, number | null]> {
  const fromMs = new Date(fromIso).getTime();
  const toMs = new Date(toIso).getTime();
  const safeFrom = Number.isFinite(fromMs) ? fromMs : Date.now() - 300_000;
  const safeTo = Number.isFinite(toMs) && toMs > safeFrom ? toMs : safeFrom + 300_000;
  const count = Math.max(10, Math.min(maxPoints, 120));
  const stepMs = (safeTo - safeFrom) / (count - 1);

  const points: Array<[string, number | null]> = [];
  for (let i = 0; i < count; i++) {
    const t = safeFrom + i * stepMs;
    // Last ~25% of timeline reflects active scenario; earlier points show nominal baseline
    const activeScenario: SimulatorScenarioKey = i >= count * 0.72 ? scenario : "normal";
    const { value } = getNominalAndFaultValue(sensorId, activeScenario, t / 2000);
    points.push([new Date(t).toISOString(), value]);
  }
  return points;
}

