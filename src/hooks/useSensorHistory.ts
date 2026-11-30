import { useQuery } from "@tanstack/react-query";
import { api } from "@/api";
import { POLL_INTERVALS_MS } from "@/config/constants";
import { queryKeys } from "./queryKeys";

export type TimeRangeOption = "5m" | "1h" | "24h";

const RANGE_MS: Record<TimeRangeOption, number> = {
  "5m": 5 * 60 * 1000,
  "1h": 60 * 60 * 1000,
  "24h": 24 * 60 * 60 * 1000,
};

export function useSensorHistory(
  sensorId: string,
  range: TimeRangeOption = "5m",
  maxPoints = 90
) {
  return useQuery({
    queryKey: queryKeys.sensorHistory(sensorId, range),
    queryFn: ({ signal }) => {
      const to = new Date();
      const from = new Date(to.getTime() - RANGE_MS[range]);
      return api.getSensorHistory(
        sensorId,
        {
          from: from.toISOString(),
          to: to.toISOString(),
          max_points: maxPoints,
        },
        signal
      );
    },
    refetchInterval: POLL_INTERVALS_MS.HISTORY_EVENTS,
    refetchIntervalInBackground: false,
    enabled: Boolean(sensorId),
  });
}

