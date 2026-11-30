export const ALARM_CODES = {
  LOW_AIR_PRESSURE: "LOW_AIR_PRESSURE",
  HYDRAULIC_OIL_LEVEL_LOW: "HYDRAULIC_OIL_LEVEL_LOW",
  HYDRAULIC_PRESSURE_LOW: "HYDRAULIC_PRESSURE_LOW",
  LUBRICATION_LEVEL_LOW: "LUBRICATION_LEVEL_LOW",
  COOLANT_FLOW_LOW: "COOLANT_FLOW_LOW",
  SPINDLE_TEMPERATURE_HIGH: "SPINDLE_TEMPERATURE_HIGH",
  ATC_POSITION_NOT_REACHED: "ATC_POSITION_NOT_REACHED",
  TOOL_CLAMP_NOT_CONFIRMED: "TOOL_CLAMP_NOT_CONFIRMED",
  SAFETY_DOOR_OPEN: "SAFETY_DOOR_OPEN",
} as const;

export type AlarmCode = (typeof ALARM_CODES)[keyof typeof ALARM_CODES];

export interface AlarmDefinition {
  code: AlarmCode;
  alarmNumber: string;
  exactText: string;
  subsystem: string;
  defaultSeverity: "warning" | "alarm";
}

export const ALARM_DEFINITIONS: AlarmDefinition[] = [
  {
    code: ALARM_CODES.LOW_AIR_PRESSURE,
    alarmNumber: "ALM-1001",
    exactText: "LOW AIR PRESSURE",
    subsystem: "Pneumatic",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.HYDRAULIC_OIL_LEVEL_LOW,
    alarmNumber: "ALM-1002",
    exactText: "HYDRAULIC OIL LEVEL LOW",
    subsystem: "Hydraulic",
    defaultSeverity: "warning",
  },
  {
    code: ALARM_CODES.HYDRAULIC_PRESSURE_LOW,
    alarmNumber: "ALM-1003",
    exactText: "HYDRAULIC PRESSURE LOW",
    subsystem: "Hydraulic",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.LUBRICATION_LEVEL_LOW,
    alarmNumber: "ALM-1004",
    exactText: "LUBRICATION LEVEL LOW",
    subsystem: "Lubrication",
    defaultSeverity: "warning",
  },
  {
    code: ALARM_CODES.COOLANT_FLOW_LOW,
    alarmNumber: "ALM-1005",
    exactText: "COOLANT FLOW LOW",
    subsystem: "Cooling",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.SPINDLE_TEMPERATURE_HIGH,
    alarmNumber: "ALM-1006",
    exactText: "SPINDLE TEMPERATURE HIGH",
    subsystem: "Spindle",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.ATC_POSITION_NOT_REACHED,
    alarmNumber: "ALM-1007",
    exactText: "ATC POSITION NOT REACHED",
    subsystem: "Motion / ATC",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.TOOL_CLAMP_NOT_CONFIRMED,
    alarmNumber: "ALM-1008",
    exactText: "TOOL CLAMP NOT CONFIRMED",
    subsystem: "Motion / ATC",
    defaultSeverity: "alarm",
  },
  {
    code: ALARM_CODES.SAFETY_DOOR_OPEN,
    alarmNumber: "ALM-1009",
    exactText: "SAFETY DOOR OPEN",
    subsystem: "Safety",
    defaultSeverity: "alarm",
  },
];

export const SEVERITY_STYLES = {
  alarm: {
    badge:
      "bg-red-500/15 text-red-400 border-red-500/40 dark:bg-red-500/15 dark:text-red-400 light:text-red-700",
    solid: "bg-red-600 text-white",
    border: "border-red-500/50",
    text: "text-red-500 dark:text-red-400",
    label: "ALARM",
  },
  warning: {
    badge:
      "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/40",
    solid: "bg-amber-500 text-slate-950",
    border: "border-amber-500/50",
    text: "text-amber-600 dark:text-amber-400",
    label: "WARNING",
  },
} as const;

export const STATUS_STYLES = {
  normal: {
    badge:
      "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400 border-emerald-500/40",
    led: "bg-emerald-500 led-glow-normal",
    text: "text-emerald-600 dark:text-emerald-400",
    label: "Normal",
  },
  warning: {
    badge:
      "bg-amber-500/15 text-amber-700 dark:text-amber-400 border-amber-500/40",
    led: "bg-amber-500 led-glow-warning",
    text: "text-amber-600 dark:text-amber-400",
    label: "Warning",
  },
  alarm: {
    badge: "bg-red-500/15 text-red-700 dark:text-red-400 border-red-500/40",
    led: "bg-red-500 led-glow-alarm",
    text: "text-red-600 dark:text-red-400",
    label: "Alarm",
  },
  no_data: {
    badge:
      "bg-slate-500/15 text-slate-600 dark:text-slate-400 border-slate-500/40",
    led: "bg-slate-400 dark:bg-slate-600",
    text: "text-slate-500 dark:text-slate-400",
    label: "No Data",
  },
  info: {
    badge:
      "bg-blue-500/15 text-blue-700 dark:text-blue-400 border-blue-500/40",
    led: "bg-blue-500 led-glow-info",
    text: "text-blue-600 dark:text-blue-400",
    label: "Info",
  },
} as const;

