import { Check, Clock, OctagonAlert, RotateCcw } from "lucide-react";
import type { Alarm } from "@/api/types";
import { Badge } from "@/components/common/ui";
import { cn } from "@/lib/utils";

export type AlarmLifecycleLabel =
  | "Active-Unacknowledged"
  | "Active-Acknowledged"
  | "Cleared-Unacknowledged"
  | "Cleared-Awaiting-Reset"
  | "Reset";

export function getAlarmLifecycleState(alarm: Alarm): AlarmLifecycleLabel {
  if (alarm.reset) return "Reset";
  if (alarm.condition_present) {
    return alarm.acknowledged
      ? "Active-Acknowledged"
      : "Active-Unacknowledged";
  }
  return alarm.acknowledged
    ? "Cleared-Awaiting-Reset"
    : "Cleared-Unacknowledged";
}

export function AlarmStateChip({ alarm }: { alarm: Alarm }) {
  const state = getAlarmLifecycleState(alarm);

  switch (state) {
    case "Active-Unacknowledged":
      return (
        <Badge className="border-red-500/50 bg-red-500/15 text-red-700 dark:text-red-300">
          <OctagonAlert className="h-3 w-3" aria-hidden="true" />
          <span>Active-Unacknowledged</span>
        </Badge>
      );
    case "Active-Acknowledged":
      return (
        <Badge className="border-amber-500/50 bg-amber-500/15 text-amber-700 dark:text-amber-300">
          <Check className="h-3 w-3" aria-hidden="true" />
          <span>Active-Acknowledged</span>
        </Badge>
      );
    case "Cleared-Unacknowledged":
      return (
        <Badge className="border-blue-500/50 bg-blue-500/15 text-blue-700 dark:text-blue-300">
          <Clock className="h-3 w-3" aria-hidden="true" />
          <span>Cleared-Unacknowledged</span>
        </Badge>
      );
    case "Cleared-Awaiting-Reset":
      return (
        <Badge className="border-emerald-500/50 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
          <RotateCcw className="h-3 w-3" aria-hidden="true" />
          <span>Cleared-Awaiting-Reset</span>
        </Badge>
      );
    case "Reset":
      return (
        <Badge className="border-slate-500/40 bg-slate-500/15 text-slate-600 dark:text-slate-300">
          <Check className="h-3 w-3" aria-hidden="true" />
          <span className={cn("font-medium")}>Reset</span>
        </Badge>
      );
  }
}

