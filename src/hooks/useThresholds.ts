import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, normalizeApiError, type ThresholdUpdatePayload } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";
import { useToast } from "./useToast";

export function useThresholds() {
  return useQuery({
    queryKey: queryKeys.thresholds,
    queryFn: ({ signal }) => api.getThresholds(signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

export function useUpdateThreshold() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: ({
      sensorId,
      payload,
    }: {
      sensorId: string;
      payload: ThresholdUpdatePayload;
    }) => api.updateThreshold(sensorId, payload),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.thresholds });
      queryClient.invalidateQueries({ queryKey: queryKeys.sensors });
      queryClient.invalidateQueries({ queryKey: queryKeys.sensorsCurrent });
      toast({
        variant: "success",
        title: "Threshold updated",
        description: `Updated thresholds for ${updated.name}.`,
      });
    },
    onError: (err) => {
      const normalized = normalizeApiError(err, true);
      toast({
        variant: "error",
        title: "Threshold update failed",
        description: normalized.message,
      });
    },
  });
}

