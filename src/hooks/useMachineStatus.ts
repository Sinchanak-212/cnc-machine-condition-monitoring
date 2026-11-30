import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useMachineStatus() {
  return useQuery({
    queryKey: queryKeys.machineStatus,
    queryFn: ({ signal }) => api.getMachineStatus(signal),
    refetchInterval: POLL_INTERVALS_MS.FAST_LIVE,
    refetchIntervalInBackground: false,
  });
}

