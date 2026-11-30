import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useSensorsCurrent() {
  return useQuery({
    queryKey: queryKeys.sensorsCurrent,
    queryFn: ({ signal }) => api.getSensorsCurrent(signal),
    refetchInterval: POLL_INTERVALS_MS.FAST_LIVE,
    refetchIntervalInBackground: false,
  });
}

