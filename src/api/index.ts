import { ENV } from "@/config/env";
import { mockApi } from "@/mocks/mockApi";
import { realApi } from "./endpoints";
import type { CncMonitorApi } from "./types";

export const api: CncMonitorApi = ENV.USE_MOCK ? mockApi : realApi;

export * from "./types";
export * from "./schemas";
export { ApiClientError, normalizeApiError } from "./client";
export type { BoschRecordingInferencePayload } from "./types";

