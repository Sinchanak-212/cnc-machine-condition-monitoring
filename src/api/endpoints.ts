import { requestJson, uploadMultipart } from "./client";
import {
  ActiveAlarmsResponseSchema,
  AlarmHistoryResponseSchema,
  AlarmSchema,
  BoschRecordingInferenceResponseSchema,
  DatasetsResponseSchema,
  DatasetUploadResponseSchema,
  EventsResponseSchema,
  HealthResponseSchema,
  HydraulicInferenceResponseSchema,
  HydraulicMetricsResponseSchema,
  HydraulicModelStatusResponseSchema,
  InferenceRunResponseSchema,
  MachineStatusResponseSchema,
  MetricsResponseSchema,
  ModelStatusResponseSchema,
  SensorHistoryResponseSchema,
  SensorsCurrentResponseSchema,
  SensorsResponseSchema,
  SimulatorStatusResponseSchema,
  ThresholdItemSchema,
  ThresholdsResponseSchema,
  TroubleshootingResponseSchema,
} from "./schemas";
import type { CncMonitorApi } from "./types";

export const realApi: CncMonitorApi = {
  getHealth(signal) {
    return requestJson("/health", HealthResponseSchema, { signal });
  },

  getSensors(signal) {
    return requestJson("/sensors", SensorsResponseSchema, { signal });
  },

  getSensorsCurrent(signal) {
    return requestJson("/sensors/current", SensorsCurrentResponseSchema, { signal });
  },

  getSensorHistory(sensorId, params, signal) {
    return requestJson(
      `/sensors/${encodeURIComponent(sensorId)}/history`,
      SensorHistoryResponseSchema,
      {
        query: {
          from: params.from,
          to: params.to,
          max_points: params.max_points,
        },
        signal,
      }
    );
  },

  getMachineStatus(signal) {
    return requestJson("/machine/status", MachineStatusResponseSchema, { signal });
  },

  getThresholds(signal) {
    return requestJson("/thresholds", ThresholdsResponseSchema, { signal });
  },

  updateThreshold(sensorId, payload) {
    return requestJson(
      `/thresholds/${encodeURIComponent(sensorId)}`,
      ThresholdItemSchema,
      {
        method: "PUT",
        body: payload,
      }
    );
  },

  getActiveAlarms(signal) {
    return requestJson("/alarms/active", ActiveAlarmsResponseSchema, { signal });
  },

  getAlarmHistory(filters, signal) {
    return requestJson("/alarms/history", AlarmHistoryResponseSchema, {
      query: {
        from: filters.from,
        to: filters.to,
        code: filters.code,
        severity: filters.severity,
        acknowledged: filters.acknowledged,
        reset: filters.reset,
        page: filters.page,
        page_size: filters.page_size,
      },
      signal,
    });
  },

  acknowledgeAlarm(alarmId, payload) {
    return requestJson(
      `/alarms/${encodeURIComponent(alarmId)}/acknowledge`,
      AlarmSchema,
      {
        method: "POST",
        body: payload,
      }
    );
  },

  resetAlarm(alarmId, payload) {
    return requestJson(
      `/alarms/${encodeURIComponent(alarmId)}/reset`,
      AlarmSchema,
      {
        method: "POST",
        body: payload,
      }
    );
  },

  getEvents(params, signal) {
    return requestJson("/events", EventsResponseSchema, {
      query: {
        limit: params?.limit,
        type: params?.type,
      },
      signal,
    });
  },

  getTroubleshooting(alarmCode, signal) {
    return requestJson("/troubleshooting", TroubleshootingResponseSchema, {
      query: alarmCode ? { alarm_code: alarmCode } : undefined,
      signal,
    });
  },

  getDatasets(signal) {
    return requestJson("/datasets", DatasetsResponseSchema, { signal });
  },

  uploadDataset(formData, onProgress) {
    return uploadMultipart(
      "/datasets/upload",
      formData,
      DatasetUploadResponseSchema,
      onProgress
    );
  },

  getModelStatus(signal) {
    return requestJson("/model/status", ModelStatusResponseSchema, { signal });
  },

  runInference(payload) {
    return requestJson("/inference/run", InferenceRunResponseSchema, {
      method: "POST",
      body: payload,
    });
  },

  getMetrics(signal) {
    return requestJson("/metrics", MetricsResponseSchema, { signal });
  },

  getHydraulicModelStatus(signal) {
    return requestJson(
      "/hydraulic/model/status",
      HydraulicModelStatusResponseSchema,
      { signal }
    );
  },

  getHydraulicMetrics(signal) {
    return requestJson(
      "/hydraulic/metrics",
      HydraulicMetricsResponseSchema,
      { signal }
    );
  },

  runHydraulicInference(payload = {}) {
    return requestJson(
      "/hydraulic/inference",
      HydraulicInferenceResponseSchema,
      { method: "POST", body: payload }
    );
  },

  getSimulatorStatus(signal) {
    return requestJson("/simulator/status", SimulatorStatusResponseSchema, {
      signal,
    });
  },

  applySimulatorScenario(scenario) {
    return requestJson("/simulator/scenario", SimulatorStatusResponseSchema, {
      method: "POST",
      body: { scenario },
    });
  },

  runBoschRecordingInference(payload) {
    return requestJson(
      "/bosch/recording/infer",
      BoschRecordingInferenceResponseSchema,
      { method: "POST", body: payload }
    );
  },
};

