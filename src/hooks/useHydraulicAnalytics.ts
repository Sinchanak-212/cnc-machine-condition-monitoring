import { useMutation, useQuery } from "@tanstack/react-query";
import { api, type HydraulicInferencePayload } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useHydraulicModelStatus() {
  return useQuery({
    queryKey: queryKeys.hydraulicModelStatus,
    queryFn: ({ signal }) => api.getHydraulicModelStatus(signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

export function useHydraulicMetrics() {
  return useQuery({
    queryKey: queryKeys.hydraulicMetrics,
    queryFn: ({ signal }) => api.getHydraulicMetrics(signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

export function useHydraulicInference() {
  return useMutation({
    mutationFn: (payload?: HydraulicInferencePayload) =>
      api.runHydraulicInference(payload),
  });
}
