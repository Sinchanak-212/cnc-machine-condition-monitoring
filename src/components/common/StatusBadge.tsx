import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  OctagonAlert,
} from "lucide-react";
import type { SensorStatus } from "@/api/types";
import { STATUS_STYLES } from "@/config/alarms";
import { cn } from "@/lib/utils";
import { Badge } from "./ui";

type VisualStatus = SensorStatus | "info";

export function StatusIcon({
  status,
  className,
}: {
  status: VisualStatus;
  className?: string;
}) {
  switch (status) {
    case "normal":
      return <CheckCircle2 className={cn("h-3.5 w-3.5", className)} aria-hidden="true" />;
    case "warning":
      return <AlertTriangle className={cn("h-3.5 w-3.5", className)} aria-hidden="true" />;
    case "alarm":
      return <OctagonAlert className={cn("h-3.5 w-3.5", className)} aria-hidden="true" />;
    case "info":
      return <Info className={cn("h-3.5 w-3.5", className)} aria-hidden="true" />;
    case "no_data":
    default:
      return <HelpCircle className={cn("h-3.5 w-3.5", className)} aria-hidden="true" />;
  }
}

export function StatusBadge({
  status,
  labelOverride,
  className,
}: {
  status: VisualStatus;
  labelOverride?: string;
  className?: string;
}) {
  const style = STATUS_STYLES[status] ?? STATUS_STYLES.no_data;
  return (
    <Badge className={cn(style.badge, className)}>
      <StatusIcon status={status} />
      <span>{labelOverride ?? style.label}</span>
    </Badge>
  );
}

export function StatusLed({
  status,
  size = "md",
}: {
  status: VisualStatus;
  size?: "sm" | "md" | "lg";
}) {
  const style = STATUS_STYLES[status] ?? STATUS_STYLES.no_data;
  const sizeClass =
    size === "sm" ? "h-2 w-2" : size === "lg" ? "h-3.5 w-3.5" : "h-2.5 w-2.5";

  return (
    <span
      className={cn("inline-block shrink-0 rounded-full", sizeClass, style.led)}
      aria-hidden="true"
    />
  );
}

