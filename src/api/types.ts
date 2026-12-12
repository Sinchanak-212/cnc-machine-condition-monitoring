import { z } from "zod";
import {
  ActiveAlarmsResponseSchema,
  AlarmHistoryResponseSchema,
  AlarmSchema,
  ApiErrorBodySchema,
  BoschRecordingInferenceResponseSchema,
  ComparisonDirectionSchema,
  DataSourceSchema,
  DatasetItemSchema,
  DatasetsResponseSchema,
  DatasetUploadResponseSchema,
  DiscreteSignalStatusSchema,
  EventItemSchema,
  EventsResponseSchema,
  HealthResponseSchema,
  HydraulicInferenceResponseSchema,
  HydraulicMetricsResponseSchema,
  HydraulicModelStatusResponseSchema,
  InferenceRunResponseSchema,
  MachineStatusResponseSchema,
  MetricsAvailableSchema,
  MetricsResponseSchema,
  ModelStatusResponseSchema,
  SensorCurrentItemSchema,
  SensorHistoryResponseSchema,
  SensorMetadataSchema,
  SensorsCurrentResponseSchema,
  SensorsResponseSchema,
  SensorStatusSchema,
  SignalQualitySchema,
  SimulatorStatusResponseSchema,
  SubsystemStatusSchema,
  ThresholdItemSchema,
  ThresholdsResponseSchema,
  TroubleshootingItemSchema,
  TroubleshootingResponseSchema,
} from "./schemas";

export type DataSource = z.infer<typeof DataSourceSchema>;
export type SensorStatus = z.infer<typeof SensorStatusSchema>;
export type SignalQuality = z.infer<typeof SignalQualitySchema>;
export type ComparisonDirection = z.infer<typeof ComparisonDirectionSchema>;
export type ApiErrorBody = z.infer<typeof ApiErrorBodySchema>;
export type HealthResponse = z.infer<typeof HealthResponseSchema>;
export type SensorMetadata = z.infer<typeof SensorMetadataSchema>;
export type SensorsResponse = z.infer<typeof SensorsResponseSchema>;
export type SensorCurrentItem = z.infer<typeof SensorCurrentItemSchema>;
export type SensorsCurrentResponse = z.infer<typeof SensorsCurrentResponseSchema>;
export type SensorHistoryResponse = z.infer<typeof SensorHistoryResponseSchema>;
export type SubsystemStatus = z.infer<typeof SubsystemStatusSchema>;
export type DiscreteSignalStatus = z.infer<typeof DiscreteSignalStatusSchema>;
export type MachineStatusResponse = z.infer<typeof MachineStatusResponseSchema>;
export type ThresholdItem = z.infer<typeof ThresholdItemSchema>;
export type ThresholdsResponse = z.infer<typeof ThresholdsResponseSchema>;
export type Alarm = z.infer<typeof AlarmSchema>;
export type ActiveAlarmsResponse = z.infer<typeof ActiveAlarmsResponseSchema>;
export type AlarmHistoryResponse = z.infer<typeof AlarmHistoryResponseSchema>;
export type EventItem = z.infer<typeof EventItemSchema>;
export type EventsResponse = z.infer<typeof EventsResponseSchema>;
export type TroubleshootingItem = z.infer<typeof TroubleshootingItemSchema>;
export type TroubleshootingResponse = z.infer<typeof TroubleshootingResponseSchema>;
export type DatasetItem = z.infer<typeof DatasetItemSchema>;
export type DatasetsResponse = z.infer<typeof DatasetsResponseSchema>;
export type DatasetUploadResponse = z.infer<typeof DatasetUploadResponseSchema>;
export type ModelStatusResponse = z.infer<typeof ModelStatusResponseSchema>;
export type InferenceRunResponse = z.infer<typeof InferenceRunResponseSchema>;
export type MetricsAvailable = z.infer<typeof MetricsAvailableSchema>;
export type MetricsResponse = z.infer<typeof MetricsResponseSchema>;
export type HydraulicModelStatusResponse = z.infer<
  typeof HydraulicModelStatusResponseSchema
>;
export type HydraulicMetricsResponse = z.infer<
  typeof HydraulicMetricsResponseSchema
>;
export type HydraulicInferenceResponse = z.infer<
  typeof HydraulicInferenceResponseSchema
>;
export type BoschRecordingInferenceResponse = z.infer<
  typeof BoschRecordingInferenceResponseSchema
>;
export type SimulatorStatusResponse = z.infer<typeof SimulatorStatusResponseSchema>;

export interface ThresholdUpdatePayload {
  warning_value: number | null;
  alarm_value: number | null;
  hysteresis: number | null;
  on_delay_s: number | null;
  updated_by: string;
}

export interface AlarmActionPayload {
  actor: string;
  note?: string;
}

export interface AlarmHistoryFilters {
  from?: string;
  to?: string;
  code?: string;
  severity?: "warning" | "alarm" | "";
  acknowledged?: "true" | "false" | "";
  reset?: "true" | "false" | "";
  page?: number;
  page_size?: number;
}

export interface InferenceRunPayload {
  model_id?: string;
  input: {
    dataset_id: string;
    window_start_index: number;
  };
}

export interface HydraulicInferencePayload {
  cycle_index?: number;
  features?: number[];
}

export interface BoschRecordingInferencePayload {
  recording_path: string;
  threshold?: number;
}

export interface CncMonitorApi {
  getHealth(signal?: AbortSignal): Promise<HealthResponse>;
  getSensors(signal?: AbortSignal): Promise<SensorsResponse>;
  getSensorsCurrent(signal?: AbortSignal): Promise<SensorsCurrentResponse>;
  getSensorHistory(
    sensorId: string,
    params: { from: string; to: string; max_points: number },
    signal?: AbortSignal
  ): Promise<SensorHistoryResponse>;
  getMachineStatus(signal?: AbortSignal): Promise<MachineStatusResponse>;
  getThresholds(signal?: AbortSignal): Promise<ThresholdsResponse>;
  updateThreshold(
    sensorId: string,
    payload: ThresholdUpdatePayload
  ): Promise<ThresholdItem>;
  getActiveAlarms(signal?: AbortSignal): Promise<ActiveAlarmsResponse>;
  getAlarmHistory(
    filters: AlarmHistoryFilters,
    signal?: AbortSignal
  ): Promise<AlarmHistoryResponse>;
  acknowledgeAlarm(alarmId: string, payload: AlarmActionPayload): Promise<Alarm>;
  resetAlarm(alarmId: string, payload: AlarmActionPayload): Promise<Alarm>;
  getEvents(
    params?: { limit?: number; type?: string },
    signal?: AbortSignal
  ): Promise<EventsResponse>;
  getTroubleshooting(
    alarmCode?: string,
    signal?: AbortSignal
  ): Promise<TroubleshootingResponse>;
  getDatasets(signal?: AbortSignal): Promise<DatasetsResponse>;
  uploadDataset(
    formData: FormData,
    onProgress?: (percent: number) => void
  ): Promise<DatasetUploadResponse>;
  getModelStatus(signal?: AbortSignal): Promise<ModelStatusResponse>;
  runInference(payload: InferenceRunPayload): Promise<InferenceRunResponse>;
  getMetrics(signal?: AbortSignal): Promise<MetricsResponse>;
  getHydraulicModelStatus(signal?: AbortSignal): Promise<HydraulicModelStatusResponse>;
  getHydraulicMetrics(signal?: AbortSignal): Promise<HydraulicMetricsResponse>;
  runHydraulicInference(
    payload?: HydraulicInferencePayload
  ): Promise<HydraulicInferenceResponse>;
  getSimulatorStatus(signal?: AbortSignal): Promise<SimulatorStatusResponse>;
  applySimulatorScenario(scenario: string): Promise<SimulatorStatusResponse>;
  runBoschRecordingInference(
    payload: BoschRecordingInferencePayload
  ): Promise<BoschRecordingInferenceResponse>;
}

