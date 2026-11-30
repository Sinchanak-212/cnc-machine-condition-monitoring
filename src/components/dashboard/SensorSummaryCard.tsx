import { memo, useMemo } from "react";
import { Line, LineChart, ResponsiveContainer } from "recharts";
import type { SensorCurrentItem, SensorMetadata } from "@/api/types";
import { MockRibbon } from "@/components/common/DataSourceBadge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Card, CardContent } from "@/components/common/ui";
import { useSensorHistory } from "@/hooks/useSensorHistory";
import { cn } from "@/lib/utils";

function formatLimitText(
  sensor: SensorCurrentItem,
  meta?: SensorMetadata
): string {
  if (sensor.kind === "switch") {
    return `Healthy state: ${meta?.healthy_state ?? "OK"}`;
  }
  const cmp = sensor.limits?.comparison ?? meta?.thresholds.comparison;
  const warn = sensor.limits?.warning_value ?? meta?.thresholds.warning_value;
  const alarm = sensor.limits?.alarm_value ?? meta?.thresholds.alarm_value;
  const unit = sensor.unit ? ` ${sensor.unit}` : "";
  const isExample =
    sensor.limits?.is_example ?? meta?.thresholds.is_example ?? true;

  const parts: string[] = [];
  if (warn !== null && warn !== undefined) parts.push(`Warn ${cmp} ${warn}${unit}`);
  if (alarm !== null && alarm !== undefined) parts.push(`Alarm ${cmp} ${alarm}${unit}`);
  if (parts.length === 0) return "No threshold configured";
  return `${parts.join(" | ")}${isExample ? " (example)" : ""}`;
}

export const SensorSummaryCard = memo(function SensorSummaryCard({
  sensor,
  meta,
}: {
  sensor: SensorCurrentItem;
  meta?: SensorMetadata;
}) {
  const historyQuery = useSensorHistory(sensor.sensor_id, "5m", 24);

  const sparkData = useMemo(() => {
    const pts = historyQuery.data?.points ?? [];
    return pts
      .filter(([, val]) => val !== null)
      .map(([ts, val]) => ({ ts, value: val as number }));
  }, [historyQuery.data?.points]);

  const strokeColor =
    sensor.status === "alarm"
      ? "#ef4444"
      : sensor.status === "warning"
      ? "#f59e0b"
      : sensor.status === "normal"
      ? "#10b981"
      : "#64748b";

  return (
    <Card
      className={cn(
        "transition-colors",
        sensor.status === "alarm" && "border-red-500/50",
        sensor.status === "warning" && "border-amber-500/50"
      )}
    >
      <CardContent className="p-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold text-foreground">
              {sensor.name}
            </p>
            <p className="font-mono text-[11px] text-muted-foreground">
              {sensor.sensor_id}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <MockRibbon />
            <StatusBadge status={sensor.status} />
          </div>
        </div>

        <div className="mt-3 flex items-end justify-between gap-3">
          <div className="min-w-0">
            {sensor.kind === "switch" ? (
              <p className="font-mono text-2xl font-bold tracking-tight text-foreground">
                {sensor.display_state}
              </p>
            ) : (
              <p className="font-mono text-2xl font-bold tracking-tight text-foreground">
                {sensor.value !== null ? sensor.value : "--"}
                {sensor.unit && (
                  <span className="ml-1 text-sm font-normal text-muted-foreground">
                    {sensor.unit}
                  </span>
                )}
              </p>
            )}
            <p className="mt-1 truncate text-[11px] text-muted-foreground">
              {formatLimitText(sensor, meta)}
            </p>
          </div>

          <div
            className="h-10 w-24 shrink-0"
            aria-label={`${sensor.name} 5 minute sparkline`}
          >
            {sparkData.length > 1 ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={sparkData}>
                  <Line
                    type={sensor.kind === "switch" ? "stepAfter" : "monotone"}
                    dataKey="value"
                    stroke={strokeColor}
                    strokeWidth={1.75}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded border border-dashed border-border text-[10px] text-muted-foreground">
                --
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
});

