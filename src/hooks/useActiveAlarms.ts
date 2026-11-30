import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useActiveAlarms() {
  return useQuery({
    queryKey: queryKeys.activeAlarms,
    queryFn: ({ signal }) => api.getActiveAlarms(signal),
    refetchInterval: POLL_INTERVALS_MS.FAST_LIVE,
    refetchIntervalInBackground: false,
  });
}

