// Delete or disable once the real backend is connected.

import { ApiClientError } from "@/api/client";
import type {
  ActiveAlarmsResponse,
  Alarm,
  AlarmActionPayload,
  AlarmHistoryFilters,
  AlarmHistoryResponse,
  CncMonitorApi,
  DatasetsResponse,
  DatasetUploadResponse,
  DiscreteSignalStatus,
  EventItem,
  EventsResponse,
  HealthResponse,
  HydraulicInferencePayload,
  HydraulicInferenceResponse,
  HydraulicMetricsResponse,
  HydraulicModelStatusResponse,
  InferenceRunPayload,
  InferenceRunResponse,
  MachineStatusResponse,
  MetricsResponse,
  ModelStatusResponse,
  SensorHistoryResponse,
  SensorsCurrentResponse,
  SensorsResponse,
  SensorStatus,
  SimulatorStatusResponse,
  SubsystemStatus,
  ThresholdItem,
  ThresholdsResponse,
  ThresholdUpdatePayload,
  TroubleshootingItem,
  TroubleshootingResponse,
} from "@/api/types";
import { ALARM_CODES } from "@/config/alarms";
import {
  INDUSTRY_REFERENCE_CITATION,
  SIMULATOR_SCENARIOS,
  SUBSYSTEM_LABELS,
  SUBSYSTEM_ORDER,
  type SimulatorScenarioKey,
} from "@/config/constants";
import { createInitialMockAlarms, MOCK_ALARM_TEMPLATES } from "./mockAlarms";
import {
  generateSyntheticCurrentSensors,
  generateSyntheticHistoryPoints,
  MOCK_MACHINE_ID,
  MOCK_SENSOR_METADATA,
  MOCK_THRESHOLDS,
} from "./mockSignals";

const initial = createInitialMockAlarms();

let activeScenario: SimulatorScenarioKey = "low_air_pressure";
let activeAlarms: Alarm[] = [...initial.active];
let historyAlarms: Alarm[] = [...initial.history];
let eventsFeed: EventItem[] = [...initial.events];
let sequenceCounter = 100;

function nextId(prefix: string): string {
  sequenceCounter += 1;
  return `${prefix}-${sequenceCounter}`;
}

function addEvent(
  type: EventItem["type"],
  message: string,
  refId: string | null = null
) {
  eventsFeed = [
    {
      id: nextId("evt-mock"),
      ts: new Date().toISOString(),
      type,
      message,
      ref_id: refId,
      source: "simulated" as const,
    },
    ...eventsFeed,
  ].slice(0, 100);
}

function recomputeAlarmResetState(alarm: Alarm): Alarm {
  if (alarm.reset) {
    return {
      ...alarm,
      can_acknowledge: false,
      can_reset: false,
      reset_blocked_reason: null,
    };
  }
  if (alarm.condition_present) {
    return {
      ...alarm,
      can_acknowledge: !alarm.acknowledged,
      can_reset: false,
      reset_blocked_reason:
        "Fault condition is still present. Correct condition before resetting.",
    };
  }
  if (!alarm.acknowledged) {
    return {
      ...alarm,
      can_acknowledge: true,
      can_reset: false,
      reset_blocked_reason: "Alarm must be acknowledged before reset.",
    };
  }
  return {
    ...alarm,
    can_acknowledge: false,
    can_reset: true,
    reset_blocked_reason: null,
  };
}

function applyMockScenarioState(scenario: SimulatorScenarioKey) {
  activeScenario = scenario;
  const nowIso = new Date().toISOString();

  const targetScenarios: Array<
    Exclude<SimulatorScenarioKey, "normal" | "multi_fault">
  > =
    scenario === "normal"
      ? []
      : scenario === "multi_fault"
      ? ["low_air_pressure", "spindle_overtemp", "door_open"]
      : [scenario];

  const targetCodes = new Set(
    MOCK_ALARM_TEMPLATES.filter((t) => targetScenarios.includes(t.scenario)).map(
      (t) => t.code
    )
  );

  // Update existing active alarms
  activeAlarms = activeAlarms.map((alarm) => {
    const stillPresent = targetCodes.has(alarm.code);
    if (!stillPresent && alarm.condition_present) {
      return recomputeAlarmResetState({
        ...alarm,
        condition_present: false,
        cleared_at: nowIso,
      });
    }
    if (stillPresent && !alarm.condition_present) {
      return recomputeAlarmResetState({
        ...alarm,
        condition_present: true,
        cleared_at: null,
      });
    }
    return recomputeAlarmResetState(alarm);
  });

  // Trigger any missing alarms for the target scenario
  for (const template of MOCK_ALARM_TEMPLATES) {
    if (!targetCodes.has(template.code)) continue;
    const exists = activeAlarms.some((a) => a.code === template.code && !a.reset);
    if (!exists) {
      const newAlarm: Alarm = recomputeAlarmResetState({
        alarm_id: nextId("alm-mock"),
        alarm_number: template.alarm_number,
        code: template.code,
        description: template.description,
        severity: template.severity,
        sensor_id: template.sensor_id,
        measured_value: template.measured_value,
        threshold_value: template.threshold_value,
        unit: template.unit,
        comparison: template.comparison,
        triggered_at: nowIso,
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
        reset_blocked_reason: null,
        functions_affected_example: template.functions_affected_example,
        threshold_is_example: true,
        source: "simulated",
      });
      activeAlarms = [newAlarm, ...activeAlarms];
      addEvent(
        template.severity === "warning" ? "warning" : "alarm",
        `${template.description} triggered (mock scenario: ${scenario})`,
        newAlarm.alarm_id
      );
    }
  }

  addEvent(
    "system",
    `Mock simulator scenario switched to "${scenario}"`,
    null
  );
}

const TROUBLESHOOTING_DATA: TroubleshootingItem[] = [
  {
    alarm_code: ALARM_CODES.LOW_AIR_PRESSURE,
    title: "LOW AIR PRESSURE",
    inspection_suggestions: [
      {
        order: 1,
        text: "Verify plant compressed air supply valve is fully open and shop manifold pressure is within expected operating range.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Inspect the machine FRL (Filter-Regulator-Lubricator) gauge, regulator setting, and check for clogged filter elements or trapped condensate.",
        requires_qualified_personnel: true,
      },
      {
        order: 3,
        text: "Listen and inspect pneumatic hoses, push-to-connect fittings, and air manifold lines for leaks.",
        requires_qualified_personnel: false,
      },
      {
        order: 4,
        text: "Verify pressure transmitter/switch wiring and 4-20 mA / 24 VDC input signal against electrical drawings.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Isolate pneumatic supply and bleed stored air pressure before disconnecting fittings or filter bowls." },
      { text: "Never bypass pneumatic pressure interlocks to force ATC or spindle operation." },
      { text: "Troubleshooting of electrical/pneumatic circuits must be performed by qualified personnel only." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual and electrical/pneumatic schematics.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.HYDRAULIC_OIL_LEVEL_LOW,
    title: "HYDRAULIC OIL LEVEL LOW",
    inspection_suggestions: [
      {
        order: 1,
        text: "Check the hydraulic reservoir sight glass with the machine in a safe, parked state.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Inspect hydraulic hoses, manifold blocks, and cylinder seals for external oil leaks.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Top up using only the exact hydraulic oil viscosity grade specified in the machine builder's manual.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Check the level transmitter or float switch assembly for sticking or wiring faults.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Depressurize hydraulic accumulators and lock out main power before servicing hydraulic tank components." },
      { text: "Clean up any spilled hydraulic oil immediately to prevent slip hazards." },
      { text: "Do not override level switches or run the hydraulic pump dry." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.HYDRAULIC_PRESSURE_LOW,
    title: "HYDRAULIC PRESSURE LOW",
    inspection_suggestions: [
      {
        order: 1,
        text: "Confirm the hydraulic power unit motor is running and verify hydraulic oil reservoir level.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Compare the mechanical pressure gauge on the hydraulic manifold against the monitored reading.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Inspect suction/return filters for blockage and check relief valve or proportional valve behavior.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Verify pressure sensor calibration and signal integrity at the PLC analog input.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "High-pressure hydraulic fluid injection hazard: never check for leaks with bare hands." },
      { text: "Release stored hydraulic accumulator pressure and apply LOTO before opening pressurized lines." },
      { text: "Never bypass hydraulic pressure interlocks (clamping/counterbalance safety)." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.LUBRICATION_LEVEL_LOW,
    title: "LUBRICATION LEVEL LOW",
    inspection_suggestions: [
      {
        order: 1,
        text: "Inspect the centralized way lubrication reservoir tank level visually.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Refill reservoir with the builder-specified slideway lubricant grade (avoid mixing incompatible oils).",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Verify float switch movement and inspect lube distribution lines for broken tubing or blocked metering orifices.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Isolate machine motion before reaching near linear guideways or lubrication manifolds." },
      { text: "Do not tape or jumper a float switch to clear a lubrication alarm; running dry damages ballscrews and ways." },
      { text: "Qualified personnel only for pump/electrical servicing." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.COOLANT_FLOW_LOW,
    title: "COOLANT FLOW LOW",
    inspection_suggestions: [
      {
        order: 1,
        text: "Check coolant sump tank level and inspect suction strainers/chip baskets for swarf blockage.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Verify manual shutoff valves along the coolant delivery manifold are open.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Check coolant pump rotation, motor overload trip, and inline filter differential pressure.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Inspect flow sensor paddle/turbine for chip fouling or verify 4-20 mA signal at PLC input.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Lock out pump power before clearing debris from strainers, impellers, or inline flow sensors." },
      { text: "Wear eye and skin protection when handling industrial metalworking coolants." },
      { text: "Do not bypass coolant flow interlocks during heavy cutting or spindle cooling cycles." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.SPINDLE_TEMPERATURE_HIGH,
    title: "SPINDLE TEMPERATURE HIGH",
    inspection_suggestions: [
      {
        order: 1,
        text: "Allow spindle to idle/cool down according to builder procedure and verify spindle chiller unit power and setpoint.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Inspect spindle chiller air condenser fins for dust buildup and verify chiller coolant level and flow.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Review recent cutting load, spindle RPM, and check for abnormal bearing noise or vibration.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Test PT100/RTD sensor resistance and transmitter scaling per electrical documentation.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Hot surface hazard around spindle nose and chiller lines; allow thermal stabilization before contact." },
      { text: "Do not force spindle rotation when thermal protection is active; bearing seizure risk." },
      { text: "Qualified personnel only for chiller refrigeration or electrical RTD diagnostics." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.ATC_POSITION_NOT_REACHED,
    title: "ATC POSITION NOT REACHED",
    inspection_suggestions: [
      {
        order: 1,
        text: "Visually inspect the tool changer magazine and swing arm from outside the safety enclosure for jammed pockets or chip obstruction.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Verify main air pressure and hydraulic pressure are within specification for ATC actuation.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Inspect the ATC home proximity sensor LED, sensing gap, and bracket alignment.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Follow builder's authorized ATC manual recovery procedure if the arm stopped mid-cycle.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "Never enter the ATC swing envelope while air, hydraulic, or servo power is enabled." },
      { text: "Stored mechanical/pneumatic energy can cause sudden arm movement; apply LOTO before manual intervention." },
      { text: "Never bypass proximity sensors or safety door interlocks during ATC recovery." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's ATC recovery manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.TOOL_CLAMP_NOT_CONFIRMED,
    title: "TOOL CLAMP NOT CONFIRMED",
    inspection_suggestions: [
      {
        order: 1,
        text: "Check whether a tool holder is properly seated in the spindle taper without chips or debris on the taper or pull stud.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Verify pneumatic/hydraulic pressure supplying the spindle drawbar release/clamp mechanism.",
        requires_qualified_personnel: false,
      },
      {
        order: 3,
        text: "Inspect drawbar clamp confirmation proximity switches and sensor LED indicators.",
        requires_qualified_personnel: true,
      },
      {
        order: 4,
        text: "Measure drawbar clamping force using a calibrated spindle force gauge if mechanical wear is suspected.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "CRITICAL HAZARD: An unconfirmed tool clamp can eject a tool holder at high speed if the spindle rotates." },
      { text: "NEVER bypass tool clamp confirmation interlocks or start the spindle without verified clamping." },
      { text: "Support heavy tool holders before releasing drawbar clamp; qualified personnel only." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's maintenance manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
  {
    alarm_code: ALARM_CODES.SAFETY_DOOR_OPEN,
    title: "SAFETY DOOR OPEN",
    inspection_suggestions: [
      {
        order: 1,
        text: "Confirm the operator enclosure door is fully closed and latched without chip buildup in the door track.",
        requires_qualified_personnel: false,
      },
      {
        order: 2,
        text: "Inspect the safety interlock actuator key and switch housing for mechanical misalignment or damage.",
        requires_qualified_personnel: true,
      },
      {
        order: 3,
        text: "Verify dual-channel safety relay status and PLC input diagnostics per machine electrical schematics.",
        requires_qualified_personnel: true,
      },
    ],
    safety_reminders: [
      { text: "NEVER defeat, tape, remove, or bypass safety door interlock switches or keys." },
      { text: "Verify safe machine stop state before opening the enclosure." },
      { text: "Only qualified safety/maintenance personnel may adjust or replace safety interlock hardware." },
    ],
    disclaimer:
      "General troubleshooting guidance only, not machine-specific instructions. Always follow the CNC builder's safety manual.",
    reference: INDUSTRY_REFERENCE_CITATION,
  },
];

function computeSubsystemStatuses(
  sensors: SensorsCurrentResponse["items"]
): SubsystemStatus[] {
  const rank: Record<SensorStatus, number> = {
    no_data: 0,
    normal: 1,
    warning: 2,
    alarm: 3,
  };

  return SUBSYSTEM_ORDER.map((key) => {
    const group = sensors.filter((s) => s.subsystem === key);
    let worst: SensorStatus = "no_data";
    for (const item of group) {
      if (rank[item.status] > rank[worst]) {
        worst = item.status;
      }
    }
    return {
      key,
      label: SUBSYSTEM_LABELS[key] ?? key,
      status: worst,
      sensor_ids: group.map((g) => g.sensor_id),
    };
  });
}

function buildDiscreteSignals(
  sensors: SensorsCurrentResponse["items"]
): DiscreteSignalStatus[] {
  return MOCK_SENSOR_METADATA.filter((m) => m.kind === "switch").map((meta) => {
    const current = sensors.find((s) => s.sensor_id === meta.sensor_id);
    const bit: 0 | 1 | null =
      current?.value === 1 ? 1 : current?.value === 0 ? 0 : null;
    return {
      sensor_id: meta.sensor_id,
      name: meta.name,
      plc_address_example: meta.plc_address_example ?? "I0.0",
      raw_bit: bit,
      healthy_state: meta.healthy_state ?? "OK",
      interpreted_state: current?.display_state ?? "UNKNOWN",
      status: current?.status ?? "no_data",
    };
  });
}

export const mockApi: CncMonitorApi = {
  async getHealth(): Promise<HealthResponse> {
    return {
      status: "ok (frontend mock)",
      server_time: new Date().toISOString(),
      demo_mode: true,
      simulator_running: true,
      model_loaded: false,
      model_version: null,
    };
  },

  async getSensors(): Promise<SensorsResponse> {
    return {
      machine_id: MOCK_MACHINE_ID,
      items: MOCK_SENSOR_METADATA,
    };
  },

  async getSensorsCurrent(): Promise<SensorsCurrentResponse> {
    const nowMs = Date.now();
    return {
      machine_id: MOCK_MACHINE_ID,
      as_of: new Date(nowMs).toISOString(),
      source: "simulated",
      items: generateSyntheticCurrentSensors(activeScenario, nowMs),
    };
  },

  async getSensorHistory(
    sensorId: string,
    params: { from: string; to: string; max_points: number }
  ): Promise<SensorHistoryResponse> {
    const meta = MOCK_SENSOR_METADATA.find((m) => m.sensor_id === sensorId);
    return {
      sensor_id: sensorId,
      unit: meta?.unit ?? null,
      source: "simulated",
      points: generateSyntheticHistoryPoints(
        sensorId,
        params.from,
        params.to,
        params.max_points,
        activeScenario
      ),
    };
  },

  async getMachineStatus(): Promise<MachineStatusResponse> {
    const nowMs = Date.now();
    const current = generateSyntheticCurrentSensors(activeScenario, nowMs);
    const subsystems = computeSubsystemStatuses(current);
    const discrete_signals = buildDiscreteSignals(current);

    const activeAlarmsCount = activeAlarms.filter(
      (a) => a.severity === "alarm" && a.condition_present
    ).length;
    const activeWarningsCount = activeAlarms.filter(
      (a) => a.severity === "warning" && a.condition_present
    ).length;
    const unacknowledgedCount = activeAlarms.filter((a) => !a.acknowledged).length;
    const awaitingResetCount = activeAlarms.filter((a) => a.can_reset).length;

    let overall: SensorStatus = "normal";
    if (activeAlarmsCount > 0 || activeAlarms.some((a) => a.severity === "alarm")) {
      overall = "alarm";
    } else if (
      activeWarningsCount > 0 ||
      activeAlarms.some((a) => a.severity === "warning")
    ) {
      overall = "warning";
    }

    return {
      machine_id: MOCK_MACHINE_ID,
      as_of: new Date(nowMs).toISOString(),
      data_source: "simulated",
      overall,
      counts: {
        active_alarms: activeAlarmsCount,
        active_warnings: activeWarningsCount,
        unacknowledged: unacknowledgedCount,
        awaiting_reset: awaitingResetCount,
      },
      subsystems,
      discrete_signals,
      note: `Frontend mock mode active (scenario: "${activeScenario}"). Readings are synthetic demo signals, not real PLC or machine telemetry.`,
    };
  },

  async getThresholds(): Promise<ThresholdsResponse> {
    return { items: MOCK_THRESHOLDS };
  },

  async updateThreshold(
    _sensorId: string,
    _payload: ThresholdUpdatePayload
  ): Promise<ThresholdItem> {
    throw new ApiClientError({
      status: 400,
      code: "MOCK_READ_ONLY",
      message: "Requires live backend",
    });
  },

  async getActiveAlarms(): Promise<ActiveAlarmsResponse> {
    const items = activeAlarms.map(recomputeAlarmResetState);
    return {
      items,
      total: items.length,
    };
  },

  async getAlarmHistory(
    filters: AlarmHistoryFilters
  ): Promise<AlarmHistoryResponse> {
    let rows = [...historyAlarms, ...activeAlarms].sort(
      (a, b) =>
        new Date(b.triggered_at).getTime() - new Date(a.triggered_at).getTime()
    );

    if (filters.code) {
      rows = rows.filter((r) => r.code === filters.code);
    }
    if (filters.severity) {
      rows = rows.filter((r) => r.severity === filters.severity);
    }
    if (filters.acknowledged === "true") {
      rows = rows.filter((r) => r.acknowledged);
    } else if (filters.acknowledged === "false") {
      rows = rows.filter((r) => !r.acknowledged);
    }
    if (filters.reset === "true") {
      rows = rows.filter((r) => r.reset);
    } else if (filters.reset === "false") {
      rows = rows.filter((r) => !r.reset);
    }
    if (filters.from) {
      const fromMs = new Date(filters.from).getTime();
      if (Number.isFinite(fromMs)) {
        rows = rows.filter((r) => new Date(r.triggered_at).getTime() >= fromMs);
      }
    }
    if (filters.to) {
      const toMs = new Date(filters.to).getTime();
      if (Number.isFinite(toMs)) {
        rows = rows.filter((r) => new Date(r.triggered_at).getTime() <= toMs);
      }
    }

    const page = filters.page ?? 1;
    const pageSize = filters.page_size ?? 10;
    const start = (page - 1) * pageSize;

    return {
      items: rows.slice(start, start + pageSize),
      total: rows.length,
      page,
      page_size: pageSize,
    };
  },

  async acknowledgeAlarm(
    alarmId: string,
    payload: AlarmActionPayload
  ): Promise<Alarm> {
    const idx = activeAlarms.findIndex((a) => a.alarm_id === alarmId);
    if (idx === -1) {
      throw new ApiClientError({
        status: 404,
        code: "ALARM_NOT_FOUND",
        message: "Alarm record not found.",
      });
    }
    const updated = recomputeAlarmResetState({
      ...activeAlarms[idx],
      acknowledged: true,
      acknowledged_at: new Date().toISOString(),
      acknowledged_by: payload.actor,
      acknowledge_note: payload.note ?? null,
    });
    activeAlarms[idx] = updated;
    addEvent(
      "ack",
      `${updated.description} acknowledged by ${payload.actor}`,
      updated.alarm_id
    );
    return updated;
  },

  async resetAlarm(
    alarmId: string,
    payload: AlarmActionPayload
  ): Promise<Alarm> {
    const idx = activeAlarms.findIndex((a) => a.alarm_id === alarmId);
    if (idx === -1) {
      throw new ApiClientError({
        status: 404,
        code: "ALARM_NOT_FOUND",
        message: "Alarm record not found.",
      });
    }
    const target = activeAlarms[idx];
    if (target.condition_present) {
      throw new ApiClientError({
        status: 409,
        code: "ALARM_CONDITION_ACTIVE",
        message:
          "409 ALARM_CONDITION_ACTIVE: Fault condition is still present. Switch scenario to normal or correct the fault before resetting.",
      });
    }
    if (!target.acknowledged) {
      throw new ApiClientError({
        status: 409,
        code: "ALARM_NOT_ACKNOWLEDGED",
        message:
          "409 ALARM_NOT_ACKNOWLEDGED: Alarm must be acknowledged before it can be reset.",
      });
    }

    const resetRecord: Alarm = {
      ...target,
      reset: true,
      reset_at: new Date().toISOString(),
      reset_by: payload.actor,
      reset_note: payload.note ?? null,
      can_acknowledge: false,
      can_reset: false,
      reset_blocked_reason: null,
    };
    activeAlarms = activeAlarms.filter((a) => a.alarm_id !== alarmId);
    historyAlarms = [resetRecord, ...historyAlarms];
    addEvent(
      "reset",
      `${resetRecord.description} reset by ${payload.actor}`,
      resetRecord.alarm_id
    );
    return resetRecord;
  },

  async getEvents(params): Promise<EventsResponse> {
    let items = [...eventsFeed];
    if (params?.type) {
      items = items.filter((e) => e.type === params.type);
    }
    if (params?.limit) {
      items = items.slice(0, params.limit);
    }
    return { items };
  },

  async getTroubleshooting(alarmCode): Promise<TroubleshootingResponse> {
    const items = alarmCode
      ? TROUBLESHOOTING_DATA.filter((item) => item.alarm_code === alarmCode)
      : TROUBLESHOOTING_DATA;
    return { items };
  },

  async getDatasets(): Promise<DatasetsResponse> {
    return { items: [] };
  },

  async uploadDataset(): Promise<DatasetUploadResponse> {
    throw new ApiClientError({
      status: 400,
      code: "MOCK_READ_ONLY",
      message: "Requires live backend",
    });
  },

  async getModelStatus(): Promise<ModelStatusResponse> {
    return {
      status: "unavailable",
      source: "none",
      reason:
        "No trained model is registered in frontend mock mode. Connect the FastAPI backend with a trained model artifact to run inference.",
    };
  },

  async runInference(_payload: InferenceRunPayload): Promise<InferenceRunResponse> {
    throw new ApiClientError({
      status: 503,
      code: "MODEL_UNAVAILABLE",
      message: "No trained model is registered.",
    });
  },

  async getMetrics(): Promise<MetricsResponse> {
    return {
      available: false,
      reason:
        "Evaluation metrics are not available until real evaluation results are served by the backend.",
    };
  },

  async getHydraulicModelStatus(): Promise<HydraulicModelStatusResponse> {
    return {
      status: "unavailable",
      source: "none",
      reason:
        "The frontend mock adapter does not provide UCI hydraulic model status. Connect the FastAPI backend to load the trained model.",
    };
  },

  async getHydraulicMetrics(): Promise<HydraulicMetricsResponse> {
    return {
      available: false,
      reason:
        "UCI hydraulic evaluation metrics are unavailable in frontend mock mode.",
    };
  },

  async runHydraulicInference(
    _payload?: HydraulicInferencePayload
  ): Promise<HydraulicInferenceResponse> {
    throw new ApiClientError({
      status: 503,
      code: "HYDRAULIC_MODEL_UNAVAILABLE",
      message: "UCI hydraulic inference requires the real FastAPI backend.",
    });
  },

  async getSimulatorStatus(): Promise<SimulatorStatusResponse> {
    return {
      enabled: true,
      running: true,
      active_scenario: activeScenario,
      available_scenarios: SIMULATOR_SCENARIOS.map((s) => s.value),
      source: "simulated",
    };
  },

  async applySimulatorScenario(
    scenario: string
  ): Promise<SimulatorStatusResponse> {
    const valid = SIMULATOR_SCENARIOS.some((s) => s.value === scenario);
    if (!valid) {
      throw new ApiClientError({
        status: 400,
        code: "INVALID_SCENARIO",
        message: `Unknown simulator scenario: ${scenario}`,
      });
    }
    applyMockScenarioState(scenario as SimulatorScenarioKey);
    return {
      enabled: true,
      running: true,
      active_scenario: activeScenario,
      available_scenarios: SIMULATOR_SCENARIOS.map((s) => s.value),
      source: "simulated",
    };
  },

  async runBoschRecordingInference(): Promise<never> {
    throw new ApiClientError({
      status: 503,
      code: "MODEL_UNAVAILABLE",
      message:
        "Bosch recording inference is not available in frontend mock mode. Set VITE_USE_MOCK=false to connect to FastAPI.",
    });
  },
};

