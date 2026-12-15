/**
 * Full-width banner displayed whenever the backend simulator is active.
 * Rendered by AppShell from the /health endpoint's `demo_mode` and
 * `simulator_running` flags. Never shown for real ingested data.
 */
export function DemoBanner({
  demoMode: _demoMode,
  simulatorRunning: _simulatorRunning,
}: {
  demoMode: boolean;
  simulatorRunning: boolean;
}) {
  return null;
}
