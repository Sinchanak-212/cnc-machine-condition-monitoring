import { z } from "zod";

export const DataSourceSchema = z.enum([
  "simulated",
  "ingested",
  "uploaded",
  "model",
  "none",
]);

export const SensorStatusSchema = z.enum([
  "normal",
  "warning",
  "alarm",
  "no_data",
]);

export const SignalQualitySchema = z.enum(["good", "stale", "bad"]);

export const ComparisonDirectionSchema = z.enum(["below", "above", "equals"]);

export const ApiErrorBodySchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.unknown().optional(),
  }),
});

export const HealthResponseSchema = z.object({
  status: z.string(),
  server_time: z.string(),
  demo_mode: z.boolean(),
  simulator_running: z.boolean(),
  model_loaded: z.boolean(),
  model_version: z.string().nullable().optional(),
});

export const SensorThresholdsSchema = z.object({
  comparison: ComparisonDirectionSchema,
  warning_value: z.number().nullable().optional(),
  alarm_value: z.number().nullable().optional(),
  hysteresis: z.number().nullable().optional(),
  on_delay_s: z.number().nullable().optional(),
  is_example: z.boolean().default(true),
});

export const SensorMetadataSchema = z.object({
  sensor_id: z.string(),
  name: z.string(),
  subsystem: z.string(),
  kind: z.enum(["switch", "transmitter"]),
  signal_type: z.string(),
  unit: z.string().nullable().optional(),
  range_min: z.number().nullable().optional(),
  range_max: z.number().nullable().optional(),
  healthy_state: z.string().nullable().optional(),
  plc_address_example: z.string().nullable().optional(),
  thresholds: SensorThresholdsSchema,
});

export const SensorsResponseSchema = z.object({
  machine_id: z.string(),
  items: z.array(SensorMetadataSchema),
});

export const SensorLimitsSummarySchema = z
  .object({
    comparison: ComparisonDirectionSchema.optional(),
    warning_value: z.number().nullable().optional(),
    alarm_value: z.number().nullable().optional(),
    is_example: z.boolean().optional(),
  })
  .nullable()
  .optional();

export const SensorCurrentItemSchema = z.object({
  sensor_id: z.string(),
  name: z.string(),
  subsystem: z.string(),
  kind: z.enum(["switch", "transmitter"]),
  unit: z.string().nullable().optional(),
  value: z.number().nullable(),
  raw_value: z.number().nullable().optional(),
  display_state: z.string(),
  status: SensorStatusSchema,
  quality: SignalQualitySchema,
  timestamp: z.string(),
  limits: SensorLimitsSummarySchema,
});

export const SensorsCurrentResponseSchema = z.object({
  machine_id: z.string(),
  as_of: z.string(),
  source: DataSourceSchema,
  items: z.array(SensorCurrentItemSchema),
});

export const SensorHistoryResponseSchema = z.object({
  sensor_id: z.string(),
  unit: z.string().nullable().optional(),
  source: DataSourceSchema,
  points: z.array(z.tuple([z.string(), z.number().nullable()])),
});

export const SubsystemStatusSchema = z.object({
  key: z.string(),
  label: z.string(),
  status: SensorStatusSchema,
  sensor_ids: z.array(z.string()),
});

export const DiscreteSignalStatusSchema = z.object({
  sensor_id: z.string(),
  name: z.string(),
  plc_address_example: z.string(),
  raw_bit: z.union([z.literal(0), z.literal(1)]).nullable(),
  healthy_state: z.string(),
  interpreted_state: z.string(),
  status: SensorStatusSchema,
});

export const MachineStatusResponseSchema = z.object({
  machine_id: z.string(),
  as_of: z.string(),
  data_source: DataSourceSchema,
  overall: SensorStatusSchema,
  counts: z.object({
    active_alarms: z.number(),
    active_warnings: z.number(),
    unacknowledged: z.number(),
    awaiting_reset: z.number(),
  }),
  subsystems: z.array(SubsystemStatusSchema),
  discrete_signals: z.array(DiscreteSignalStatusSchema),
  note: z.string(),
});

export const ThresholdItemSchema = z.object({
  sensor_id: z.string(),
  name: z.string(),
  subsystem: z.string(),
  kind: z.enum(["switch", "transmitter"]),
  unit: z.string().nullable().optional(),
  comparison: ComparisonDirectionSchema,
  warning_value: z.number().nullable(),
  alarm_value: z.number().nullable(),
  hysteresis: z.number().nullable().optional(),
  on_delay_s: z.number().nullable().optional(),
  is_example: z.boolean(),
  updated_at: z.string().nullable().optional(),
  updated_by: z.string().nullable().optional(),
});

export const ThresholdsResponseSchema = z.object({
  items: z.array(ThresholdItemSchema),
});

export const AlarmSchema = z.object({
  alarm_id: z.string(),
  alarm_number: z.string(),
  code: z.string(),
  description: z.string(),
  severity: z.enum(["warning", "alarm"]),
  sensor_id: z.string(),
  measured_value: z.union([z.number(), z.string()]).nullable(),
  threshold_value: z.union([z.number(), z.string()]).nullable(),
  unit: z.string().nullable().optional(),
  comparison: z.string().nullable().optional(),
  triggered_at: z.string(),
  cleared_at: z.string().nullable().optional(),
  condition_present: z.boolean(),
  acknowledged: z.boolean(),
  acknowledged_at: z.string().nullable().optional(),
  acknowledged_by: z.string().nullable().optional(),
  acknowledge_note: z.string().nullable().optional(),
  reset: z.boolean(),
  reset_at: z.string().nullable().optional(),
  reset_by: z.string().nullable().optional(),
  reset_note: z.string().nullable().optional(),
  can_acknowledge: z.boolean(),
  can_reset: z.boolean(),
  reset_blocked_reason: z.string().nullable().optional(),
  functions_affected_example: z.string().nullable().optional(),
  threshold_is_example: z.boolean(),
  source: DataSourceSchema,
});

export const ActiveAlarmsResponseSchema = z.object({
  items: z.array(AlarmSchema),
  total: z.number(),
});

export const AlarmHistoryResponseSchema = z.object({
  items: z.array(AlarmSchema),
  total: z.number(),
  page: z.number(),
  page_size: z.number(),
});

export const EventItemSchema = z.object({
  id: z.string(),
  ts: z.string(),
  type: z.enum(["alarm", "warning", "ack", "reset", "system", "info"]),
  message: z.string(),
  ref_id: z.string().nullable().optional(),
  source: DataSourceSchema,
});

export const EventsResponseSchema = z.object({
  items: z.array(EventItemSchema),
});

export const TroubleshootingItemSchema = z.object({
  alarm_code: z.string(),
  title: z.string(),
  inspection_suggestions: z.array(
    z.object({
      order: z.number(),
      text: z.string(),
      requires_qualified_personnel: z.boolean(),
    })
  ),
  safety_reminders: z.array(
    z.object({
      text: z.string(),
    })
  ),
  disclaimer: z.string(),
  reference: z.string(),
});

export const TroubleshootingResponseSchema = z.object({
  items: z.array(TroubleshootingItemSchema),
});

export const DatasetValidationResultSchema = z.object({
  valid: z.boolean().optional(),
  columns: z.array(z.string()).optional(),
  row_count: z.number().nullable().optional(),
  estimated_sampling_rate_hz: z.number().nullable().optional(),
  warnings: z.array(z.string()).optional(),
});

export const DatasetItemSchema = z.object({
  dataset_id: z.string(),
  name: z.string(),
  filename: z.string(),
  description: z.string().nullable().optional(),
  file_size_bytes: z.number().nullable().optional(),
  uploaded_at: z.string(),
  source: DataSourceSchema,
  validation: DatasetValidationResultSchema.nullable().optional(),
});

export const DatasetsResponseSchema = z.object({
  items: z.array(DatasetItemSchema),
});

export const DatasetUploadResponseSchema = z.object({
  dataset: DatasetItemSchema,
  validation: DatasetValidationResultSchema,
});

export const ModelStatusResponseSchema = z.object({
  status: z.enum(["unavailable", "ready"]),
  source: DataSourceSchema,
  reason: z.string().nullable().optional(),
  model_id: z.string().nullable().optional(),
  version: z.string().nullable().optional(),
  task: z.string().nullable().optional(),
  dataset_name: z.string().nullable().optional(),
  classes: z.array(z.string()).nullable().optional(),
  input_spec: z.record(z.unknown()).nullable().optional(),
  trained_at: z.string().nullable().optional(),
});

export const InferenceRunResponseSchema = z.object({
  status: z.literal("ok"),
  source: z.literal("model"),
  model_id: z.string(),
  model_version: z.string(),
  inference_time_ms: z.number(),
  prediction: z.object({
    label: z.string(),
    classes: z.array(z.string()),
    probabilities: z.record(z.number()),
  }),
  signals_preview: z.object({
    channels: z.array(z.string()),
    sampling_rate_hz: z.number().optional(),
    samples: z.array(z.record(z.number())),
  }),
});

export const MetricsUnavailableSchema = z.object({
  available: z.literal(false),
  reason: z.string(),
});

export const MetricsAvailableSchema = z.object({
  available: z.literal(true),
  model_id: z.string(),
  evaluated_on: z.string(),
  metrics: z.record(z.number()),
  confusion_matrix: z.object({
    labels: z.array(z.string()),
    matrix: z.array(z.array(z.number())),
  }),
  per_class: z.array(
    z.object({
      class_name: z.string(),
      precision: z.number().nullable().optional(),
      recall: z.number().nullable().optional(),
      f1: z.number().nullable().optional(),
      support: z.number().nullable().optional(),
    })
  ),
  history: z
    .array(
      z.object({
        epoch: z.number(),
        train_loss: z.number().nullable().optional(),
        val_loss: z.number().nullable().optional(),
        train_acc: z.number().nullable().optional(),
        val_acc: z.number().nullable().optional(),
      })
    )
    .nullable()
    .optional(),
});

export const MetricsResponseSchema = z.discriminatedUnion("available", [
  MetricsUnavailableSchema,
  MetricsAvailableSchema,
]);

export const HydraulicModelStatusResponseSchema = z.object({
  status: z.enum(["unavailable", "ready"]),
  source: z.enum(["model", "none"]),
  reason: z.string().nullable().optional(),
  model_id: z.string().nullable().optional(),
  version: z.string().nullable().optional(),
  task: z.string().nullable().optional(),
  dataset_name: z.string().nullable().optional(),
  dataset_source: z.string().nullable().optional(),
  trained_at: z.string().nullable().optional(),
  input_spec: z.record(z.unknown()).nullable().optional(),
  targets: z.record(z.unknown()).nullable().optional(),
  training: z.record(z.unknown()).nullable().optional(),
  data: z.record(z.unknown()).nullable().optional(),
});

export const HydraulicMetricsUnavailableSchema = z.object({
  available: z.literal(false),
  reason: z.string().nullable().optional(),
});

const HydraulicPerClassMetricSchema = z.object({
  value: z.number(),
  label: z.string(),
  precision: z.number(),
  recall: z.number(),
  f1: z.number(),
  support: z.number(),
});

const HydraulicTargetMetricsSchema = z.object({
  metrics: z.object({
    accuracy: z.number(),
    precision_macro: z.number(),
    recall_macro: z.number(),
    f1_macro: z.number(),
  }),
  confusion_matrix: z.object({
    labels: z.array(z.string()),
    numeric_labels: z.array(z.number()),
    matrix: z.array(z.array(z.number())),
  }),
  per_class: z.array(HydraulicPerClassMetricSchema),
  weak_classes: z.array(HydraulicPerClassMetricSchema),
});

export const HydraulicMetricsAvailableSchema = z.object({
  available: z.literal(true),
  model_id: z.string(),
  version: z.string(),
  evaluated_on: z.string(),
  overall: z.object({
    exact_match_accuracy: z.number(),
    mean_target_accuracy: z.number(),
    mean_target_f1_macro: z.number(),
    n_cycles: z.number(),
  }),
  targets: z.record(HydraulicTargetMetricsSchema),
  training: z.record(z.unknown()).nullable().optional(),
  history: z
    .array(z.record(z.union([z.number(), z.string()])))
    .nullable()
    .optional(),
});

export const HydraulicMetricsResponseSchema = z.discriminatedUnion("available", [
  HydraulicMetricsUnavailableSchema,
  HydraulicMetricsAvailableSchema,
]);

export const HydraulicInferenceResponseSchema = z.object({
  status: z.literal("ok"),
  source: z.literal("model"),
  model_id: z.string(),
  model_version: z.string(),
  inference_time_ms: z.number(),
  cycle_index: z.number().nullable().optional(),
  predictions: z.record(
    z.object({
      value: z.number(),
      label: z.string(),
      confidence: z.number(),
      probabilities: z.array(
        z.object({
          value: z.number(),
          label: z.string(),
          probability: z.number(),
        })
      ),
    })
  ),
});

export const SimulatorStatusResponseSchema = z.object({
  enabled: z.boolean(),
  running: z.boolean(),
  active_scenario: z.string(),
  available_scenarios: z.array(z.string()),
  source: DataSourceSchema,
});

// ---------------------------------------------------------------------------
// Bosch recording-level inference
// ---------------------------------------------------------------------------

export const BoschRecordingInferenceInSchema = z.object({
  recording_path: z.string(),
  threshold: z.number().optional(),
});

export const BoschRecordingInferenceResponseSchema = z.object({
  status: z.literal("ok"),
  source: z.literal("model"),
  model_id: z.string(),
  model_version: z.string(),
  inference_time_ms: z.number(),
  prediction: z.object({
    label: z.string(),
    bad_probability: z.number(),
    threshold: z.number(),
  }),
  recording: z.object({
    n_samples: z.number(),
    window_count: z.number(),
    machine: z.string().nullable().optional(),
    operation: z.string().nullable().optional(),
    label_hint: z.string().nullable().optional(),
  }),
});

