import { memo, useMemo, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  DataSource,
  SensorCurrentItem,
  SensorMetadata,
} from "@/api/types";
import { ErrorState, PanelSkeleton } from "@/components/common/States";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/common/ui";
import { useSensorHistory, type TimeRangeOption } from "@/hooks/useSensorHistory";
import { cn, formatShortTime } from "@/lib/utils";

const TIME_RANGES: Array<{ key: TimeRangeOption; label: string }> = [
  { key: "5m", label: "5 min" },
  { key: "1h", label: "1 h" },
  { key: "24h", label: "24 h" },
];

const QUALITY_STYLES = {
  good: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  stale: "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  bad: "border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300",
} as const;

export const SensorDetailPanel = memo(function SensorDetailPanel({
  sensor,
  meta,
  globalSource,
}: {
  sensor: SensorCurrentItem;
  meta?: SensorMetadata;
  globalSource: DataSource;
}) {
  const [range, setRange] = useState<TimeRangeOption>("5m");
  const [scalingExpanded, setScalingExpanded] = useState(false);

  const historyQuery = useSensorHistory(sensor.sensor_id, range, 90);
  const sourceLabel = historyQuery.data?.source ?? globalSource;

  const chartData = useMemo(() => {
    const pts = historyQuery.data?.points ?? [];
    return pts.map(([ts, val]) => ({
      ts,
      timeLabel: formatShortTime(ts),
      value: val,
    }));
  }, [historyQuery.data?.points]);

  const warningVal =
    sensor.limits?.warning_value ?? meta?.thresholds.warning_value ?? null;
  const alarmVal =
    sensor.limits?.alarm_value ?? meta?.thresholds.alarm_value ?? null;
  const isFourToTwentyMa = meta?.signal_type === "4-20mA";

  const fullScale =
    meta?.range_min !== null &&
    meta?.range_min !== undefined &&
    meta?.range_max !== null &&
    meta?.range_max !== undefined
      ? meta.range_max - meta.range_min
      : null;

  const summaryText = useMemo(() => {
    if (sensor.kind === "switch") {
      return `${sensor.name} discrete state is ${sensor.display_state} (quality: ${sensor.quality}, source: ${sourceLabel}).`;
    }
    return `${sensor.name} reading is ${sensor.value ?? "unavailable"}${
      sensor.unit ? ` ${sensor.unit}` : ""
    } with status ${sensor.status}, quality ${sensor.quality}, data source ${sourceLabel}.`;
  }, [sensor, sourceLabel]);

  return (
    <Card
      className={cn(
        sensor.status === "alarm" && "border-red-500/50",
        sensor.status === "warning" && "border-amber-500/50"
      )}
    >
      <CardHeader className="pb-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <CardTitle className="flex items-center gap-2 text-sm">
              <span>{sensor.name}</span>
              {globalSource === "simulated" && (
                <span className="inline-flex items-center gap-1 rounded border border-amber-500/50 bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-amber-700 dark:text-amber-300">
                  DEMO
                </span>
              )}
            </CardTitle>
            <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
              {sensor.sensor_id} | {meta?.signal_type ?? sensor.kind} | source:{" "}
              {sourceLabel}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge className={QUALITY_STYLES[sensor.quality]}>
              Quality: {sensor.quality}
            </Badge>
            <StatusBadge status={sensor.status} />
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="font-mono text-2xl font-bold text-foreground">
            {sensor.kind === "switch" ? (
              <span>{sensor.display_state}</span>
            ) : (
              <>
                <span>{sensor.value !== null ? sensor.value : "--"}</span>
                {sensor.unit && (
                  <span className="ml-1 text-sm font-normal text-muted-foreground">
                    {sensor.unit}
                  </span>
                )}
              </>
            )}
          </div>

          <div
            className="inline-flex rounded-md border border-border bg-muted/40 p-0.5"
            role="group"
            aria-label={`Time range for ${sensor.name}`}
          >
            {TIME_RANGES.map((opt) => (
              <button
                key={opt.key}
                type="button"
                onClick={() => setRange(opt.key)}
                className={cn(
                  "rounded px-2 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  range === opt.key
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div
          className="h-44 w-full"
          role="img"
          aria-label={summaryText}
        >
          {historyQuery.isLoading ? (
            <PanelSkeleton rows={2} className="h-full border-0 shadow-none" />
          ) : historyQuery.isError ? (
            <ErrorState
              title="History unavailable"
              error={historyQuery.error}
              onRetry={() => historyQuery.refetch()}
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart
                data={chartData}
                margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="hsl(var(--border))"
                  opacity={0.5}
                />
                <XAxis
                  dataKey="timeLabel"
                  tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                  minTickGap={24}
                />
                <YAxis
                  tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                  domain={sensor.kind === "switch" ? [0, 1] : ["auto", "auto"]}
                  ticks={sensor.kind === "switch" ? [0, 1] : undefined}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "hsl(var(--card))",
                    borderColor: "hsl(var(--border))",
                    fontSize: "12px",
                    borderRadius: "6px",
                  }}
                  formatter={(val: unknown) => [
                    sensor.kind === "switch"
                      ? val === 1
                        ? `1 (${meta?.healthy_state ?? "OK"})`
                        : "0 (FAULT)"
                      : `${val ?? "--"}${sensor.unit ? ` ${sensor.unit}` : ""}`,
                    `Value (${sourceLabel})`,
                  ]}
                  labelFormatter={(label) => `Time: ${label} | Source: ${sourceLabel}`}
                />
                {sensor.kind === "transmitter" && warningVal !== null && (
                  <ReferenceLine
                    y={warningVal}
                    stroke="#f59e0b"
                    strokeDasharray="4 4"
                    label={{
                      value: `Warn ${warningVal}`,
                      position: "insideTopRight",
                      fill: "#f59e0b",
                      fontSize: 10,
                    }}
                  />
                )}
                {sensor.kind === "transmitter" && alarmVal !== null && (
                  <ReferenceLine
                    y={alarmVal}
                    stroke="#ef4444"
                    strokeDasharray="4 4"
                    label={{
                      value: `Alarm ${alarmVal}`,
                      position: "insideBottomRight",
                      fill: "#ef4444",
                      fontSize: 10,
                    }}
                  />
                )}
                <Line
                  type={sensor.kind === "switch" ? "stepAfter" : "monotone"}
                  dataKey="value"
                  stroke="#06b6d4"
                  strokeWidth={2}
                  dot={false}
                  isAnimationActive={false}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

        <p className="text-[11px] text-muted-foreground">{summaryText}</p>

        {isFourToTwentyMa && (
          <div className="rounded-md border border-border bg-muted/30">
            <button
              type="button"
              onClick={() => setScalingExpanded((v) => !v)}
              aria-expanded={scalingExpanded}
              className="flex w-full items-center justify-between px-3 py-2 text-xs font-medium text-foreground hover:bg-muted/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <span>Signal scaling (4-20 mA display reference)</span>
              {scalingExpanded ? (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
            {scalingExpanded && (
              <div className="space-y-1 border-t border-border px-3 py-2.5 font-mono text-[11px] text-muted-foreground">
                <p>
                  Raw input:{" "}
                  <span className="text-foreground">
                    {sensor.raw_value !== null && sensor.raw_value !== undefined
                      ? `${sensor.raw_value} mA`
                      : "--"}
                  </span>
                </p>
                <p>
                  Range (API):{" "}
                  <span className="text-foreground">
                    {meta?.range_min ?? "--"} to {meta?.range_max ?? "--"}{" "}
                    {sensor.unit ?? ""}
                  </span>
                </p>
                <p>
                  Formula:{" "}
                  <span className="text-foreground">
                    ((mA - 4) / 16) x {fullScale ?? "full_scale"} +{" "}
                    {meta?.range_min ?? 0}
                  </span>
                </p>
                <p>
                  Engineering value (API):{" "}
                  <span className="font-semibold text-primary">
                    {sensor.value !== null ? sensor.value : "--"}{" "}
                    {sensor.unit ?? ""}
                  </span>
                </p>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
});

