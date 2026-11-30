import { AlertTriangle, ChevronRight, OctagonAlert } from "lucide-react";
import { Link } from "react-router-dom";
import type { Alarm } from "@/api/types";
import { cn } from "@/lib/utils";

export function AlarmBanner({ alarms }: { alarms: Alarm[] }) {
  if (alarms.length === 0) return null;

  const highestAlarm =
    alarms.find((a) => a.severity === "alarm") ?? alarms[0];
  const isCritical = highestAlarm.severity === "alarm";

  return (
    <Link
      to="/alarms"
      role="status"
      aria-live="polite"
      className={cn(
        "flex items-center justify-between gap-3 border-b px-4 py-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring no-print",
        isCritical
          ? "border-red-500/50 bg-red-600/15 text-red-700 hover:bg-red-600/20 dark:text-red-200"
          : "border-amber-500/50 bg-amber-500/15 text-amber-800 hover:bg-amber-500/20 dark:text-amber-200"
      )}
    >
      <div className="flex min-w-0 items-center gap-2">
        {isCritical ? (
          <OctagonAlert className="h-4 w-4 shrink-0 text-red-500" aria-hidden="true" />
        ) : (
          <AlertTriangle
            className="h-4 w-4 shrink-0 text-amber-500"
            aria-hidden="true"
          />
        )}
        <span className="font-mono font-bold uppercase">
          {highestAlarm.alarm_number}
        </span>
        <span className="truncate font-semibold">
          {highestAlarm.description}
        </span>
        <span className="shrink-0 rounded border border-current/30 px-1.5 py-0.5 font-mono text-[11px] font-bold">
          {alarms.length} active
        </span>
      </div>
      <span className="inline-flex shrink-0 items-center gap-1 text-[11px] underline-offset-2 hover:underline">
        Open Alarms
        <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
      </span>
    </Link>
  );
}

