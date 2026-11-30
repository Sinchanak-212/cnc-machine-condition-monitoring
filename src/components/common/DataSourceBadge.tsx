import { AlertTriangle, CheckCircle2, Database, Info } from "lucide-react";
import type { DataSource } from "@/api/types";
import { ENV } from "@/config/env";
import { cn } from "@/lib/utils";
import { Badge } from "./ui";

export function DataSourceBadge({
  source,
  className,
}: {
  source?: DataSource;
  className?: string;
}) {
  if (ENV.USE_MOCK) {
    return (
      <Badge
        className={cn(
          "border-amber-500/50 bg-amber-500/15 text-amber-700 dark:text-amber-300 font-semibold tracking-wide",
          className
        )}
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>FRONTEND MOCK DATA</span>
      </Badge>
    );
  }

  if (source === "ingested") {
    return (
      <Badge
        className={cn(
          "border-emerald-500/50 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 font-semibold tracking-wide",
          className
        )}
      >
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>INGESTED DATA (via API)</span>
      </Badge>
    );
  }

  if (source === "simulated") {
    return (
      <Badge
        className={cn(
          "border-amber-500/50 bg-amber-500/15 text-amber-700 dark:text-amber-300 font-semibold tracking-wide",
          className
        )}
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>SIMULATED DATA (backend simulator)</span>
      </Badge>
    );
  }

  if (source === "uploaded" || source === "model") {
    return (
      <Badge
        className={cn(
          "border-blue-500/50 bg-blue-500/15 text-blue-700 dark:text-blue-300 font-semibold tracking-wide",
          className
        )}
      >
        <Database className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{source === "model" ? "MODEL OUTPUT" : "UPLOADED DATASET"}</span>
      </Badge>
    );
  }

  return (
    <Badge
      className={cn(
        "border-slate-500/40 bg-slate-500/15 text-slate-600 dark:text-slate-300",
        className
      )}
    >
      <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>DATA SOURCE: {source ? source.toUpperCase() : "UNKNOWN"}</span>
    </Badge>
  );
}

export function MockRibbon({ className }: { className?: string }) {
  if (!ENV.USE_MOCK) return null;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border border-amber-500/50 bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase tracking-wider text-amber-700 dark:text-amber-300",
        className
      )}
    >
      MOCK
    </span>
  );
}

