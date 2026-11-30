import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, normalizeApiError, type AlarmActionPayload } from "@/api";
import { queryKeys } from "./queryKeys";
import { useToast } from "./useToast";

export function useAckAlarm() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: ({
      alarmId,
      payload,
    }: {
      alarmId: string;
      payload: AlarmActionPayload;
    }) => api.acknowledgeAlarm(alarmId, payload),
    onSuccess: (alarm) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.activeAlarms });
      queryClient.invalidateQueries({ queryKey: ["alarms", "history"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.machineStatus });
      queryClient.invalidateQueries({ queryKey: ["events"] });
      toast({
        variant: "success",
        title: "Alarm acknowledged",
        description: `${alarm.description} acknowledged by ${alarm.acknowledged_by ?? "operator"}.`,
      });
    },
    onError: (err) => {
      const normalized = normalizeApiError(err, false);
      toast({
        variant: "error",
        title: `Acknowledge failed (${normalized.code})`,
        description: normalized.message,
      });
    },
  });
}

