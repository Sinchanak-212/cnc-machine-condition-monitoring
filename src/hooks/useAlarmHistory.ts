import { useQuery } from "@tanstack/react-query";
import { api, type AlarmHistoryFilters } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useAlarmHistory(filters: AlarmHistoryFilters) {
  return useQuery({
    queryKey: queryKeys.alarmHistory(filters as Record<string, unknown>),
    queryFn: ({ signal }) => api.getAlarmHistory(filters, signal),
    refetchInterval: POLL_INTERVALS_MS.HISTORY_EVENTS,
    refetchIntervalInBackground: false,
  });
}

