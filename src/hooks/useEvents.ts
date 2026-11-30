import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useEvents(limit = 20, type?: string) {
  return useQuery({
    queryKey: queryKeys.events(limit, type),
    queryFn: ({ signal }) => api.getEvents({ limit, type }, signal),
    refetchInterval: POLL_INTERVALS_MS.HISTORY_EVENTS,
    refetchIntervalInBackground: false,
  });
}

