import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, normalizeApiError } from "@/api";
import { queryKeys } from "./queryKeys";
import { useToast } from "./useToast";

export function useSimulatorStatus() {
  return useQuery({
    queryKey: queryKeys.simulatorStatus,
    queryFn: ({ signal }) => api.getSimulatorStatus(signal),
    retry: false,
  });
}

export function useApplySimulatorScenario() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: (scenario: string) => api.applySimulatorScenario(scenario),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.simulatorStatus });
      queryClient.invalidateQueries({ queryKey: queryKeys.sensorsCurrent });
      queryClient.invalidateQueries({ queryKey: ["sensors", "history"] });
      queryClient.invalidateQueries({ queryKey: queryKeys.machineStatus });
      queryClient.invalidateQueries({ queryKey: queryKeys.activeAlarms });
      queryClient.invalidateQueries({ queryKey: ["alarms", "history"] });
      queryClient.invalidateQueries({ queryKey: ["events"] });
      toast({
        variant: "info",
        title: "Simulator scenario applied",
        description: `Active demo scenario: ${res.active_scenario}.`,
      });
    },
    onError: (err) => {
      const normalized = normalizeApiError(err, false);
      toast({
        variant: "error",
        title: "Scenario update failed",
        description: normalized.message,
      });
    },
  });
}

