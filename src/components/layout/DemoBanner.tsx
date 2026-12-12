import { AlertTriangle } from "lucide-react";

/**
 * Full-width banner displayed whenever the backend simulator is active.
 * Rendered by AppShell from the /health endpoint's `demo_mode` and
 * `simulator_running` flags. Never shown for real ingested data.
 */
export function DemoBanner({
  demoMode,
  simulatorRunning,
}: {
  demoMode: boolean;
  simulatorRunning: boolean;
}) {
  if (!demoMode && !simulatorRunning) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex items-center justify-center gap-2 border-b border-amber-500/60 bg-amber-500/15 px-4 py-2 text-xs font-semibold tracking-wide text-amber-800 dark:text-amber-200 no-print"
    >
      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
      <span>
        DEMO MODE — SIMULATED SENSOR DATA &nbsp;·&nbsp; Readings are synthetic
        and do not represent a real CNC machine or real PLC telemetry.
      </span>
    </div>
  );
}
