import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => api.getHealth(signal),
    refetchInterval: POLL_INTERVALS_MS.HEALTH,
    refetchIntervalInBackground: false,
    retry: 1,
  });
}

