export const queryKeys = {
  health: ["health"] as const,
  sensors: ["sensors"] as const,
  sensorsCurrent: ["sensors", "current"] as const,
  sensorHistory: (sensorId: string, rangeKey: string) =>
    ["sensors", "history", sensorId, rangeKey] as const,
  machineStatus: ["machine", "status"] as const,
  activeAlarms: ["alarms", "active"] as const,
  alarmHistory: (filters: Record<string, unknown>) =>
    ["alarms", "history", filters] as const,
  thresholds: ["thresholds"] as const,
  events: (limit?: number, type?: string) =>
    ["events", { limit, type }] as const,
  troubleshooting: (alarmCode?: string) =>
    ["troubleshooting", alarmCode ?? "all"] as const,
  modelStatus: ["model", "status"] as const,
  metrics: ["metrics"] as const,
  hydraulicModelStatus: ["hydraulic", "model", "status"] as const,
  hydraulicMetrics: ["hydraulic", "metrics"] as const,
  datasets: ["datasets"] as const,
  simulatorStatus: ["simulator", "status"] as const,
};

