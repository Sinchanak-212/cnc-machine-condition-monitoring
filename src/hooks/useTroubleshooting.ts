import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useTroubleshooting(alarmCode?: string) {
  return useQuery({
    queryKey: queryKeys.troubleshooting(alarmCode),
    queryFn: ({ signal }) => api.getTroubleshooting(alarmCode, signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

