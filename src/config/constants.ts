import { ENV } from "./env";

export const APP_NAME = ENV.APP_NAME;

export const PROJECT_TITLE =
  "Deep Learning-Based CNC Machine Condition Monitoring and Fault Detection Using Industrial Sensor Data";

export const PROJECT_METADATA = {
  institution: "[Institution / Department Placeholder]",
  team: "[Student / Team Members Placeholder]",
  supervisor: "[Faculty Supervisor Placeholder]",
  academicTerm: "[Academic Year / Semester Placeholder]",
} as const;

export const POLL_INTERVALS_MS = {
  FAST_LIVE: 2000,
  HISTORY_EVENTS: 5000,
  HEALTH: 15000,
  STATIC_STALE_TIME: 5 * 60 * 1000,
} as const;

export const DATASET_UPLOAD_CONFIG = {
  ACCEPTED_EXTENSIONS: [".h5", ".csv"] as const,
  MAX_SIZE_BYTES: 100 * 1024 * 1024, // 100 MB
  MAX_SIZE_LABEL: "100 MB",
} as const;

export const BOSCH_DATASET_INFO = {
  name: "Bosch CNC Machining Dataset",
  citation:
    "Tnani, M.-A., Feil, M., & Diepold, K. (2022). Smart Data Collection System for Brownfield CNC Milling Machines: A New Benchmark Dataset for Data-Driven Machine Monitoring. Procedia CIRP, 107, 131-136.",
  license: "CC BY 4.0",
  sensor: "Tri-axial accelerometer (X, Y, Z axes), 2 kHz sampling rate",
  scope: "Real production CNC milling machines (3 machines x 15 processes)",
  labels: '"good" (normal operation) or "bad" (anomalous vibration)',
  expectedFormat:
    "HDF5 (.h5) containing 3-channel acceleration array (X, Y, Z) sampled at 2 kHz, or CSV export with matching tri-axial columns.",
  repoUrl: "https://github.com/boschresearch/CNC_Machining",
} as const;

export const INDUSTRY_REFERENCE_CITATION =
  "CNC Machine Sensors - Working Principle & HMI Guide (Industry Reference)";

export const SUBSYSTEM_ORDER = [
  "pneumatic",
  "hydraulic",
  "lubrication",
  "cooling",
  "spindle",
  "motion_atc",
  "safety",
] as const;

export const SUBSYSTEM_LABELS: Record<string, string> = {
  pneumatic: "Pneumatic",
  hydraulic: "Hydraulic",
  lubrication: "Lubrication",
  cooling: "Cooling",
  spindle: "Spindle",
  motion_atc: "Motion / ATC",
  safety: "Safety",
};

export const SIMULATOR_SCENARIOS = [
  { value: "normal", label: "Normal Operation" },
  { value: "warning_only", label: "Warning-Only Operation" },
  { value: "low_air_pressure", label: "Low Air Pressure" },
  { value: "low_hydraulic_oil", label: "Hydraulic Oil Level Low" },
  { value: "low_hydraulic_pressure", label: "Hydraulic Pressure Low" },
  { value: "low_lube", label: "Lubrication Level Low" },
  { value: "low_coolant_flow", label: "Coolant Flow Low" },
  { value: "spindle_overtemp", label: "Spindle Temperature High" },
  { value: "atc_fault", label: "ATC Position Not Reached" },
  { value: "tool_clamp_fault", label: "Tool Clamp Not Confirmed" },
  { value: "door_open", label: "Safety Door Open" },
  { value: "multi_fault", label: "Multi-Fault Scenario" },
] as const;

export type SimulatorScenarioKey = (typeof SIMULATOR_SCENARIOS)[number]["value"];

