import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useSensors() {
  return useQuery({
    queryKey: queryKeys.sensors,
    queryFn: ({ signal }) => api.getSensors(signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

