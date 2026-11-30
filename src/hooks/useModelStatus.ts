import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export function useModelStatus() {
  return useQuery({
    queryKey: queryKeys.modelStatus,
    queryFn: ({ signal }) => api.getModelStatus(signal),
    staleTime: POLL_INTERVALS_MS.STATIC_STALE_TIME,
  });
}

