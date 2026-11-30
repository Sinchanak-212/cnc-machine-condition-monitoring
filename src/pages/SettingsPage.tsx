import { useEffect, useState } from "react";
import { AlertTriangle, Edit3, Play, Server, Sliders } from "lucide-react";
import type { ThresholdItem } from "@/api/types";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  ModalDialog,
  Select,
} from "@/components/common/ui";
import { SIMULATOR_SCENARIOS } from "@/config/constants";
import { ENV } from "@/config/env";
import {
  useApplySimulatorScenario,
  useSimulatorStatus,
} from "@/hooks/useSimulator";
import { useThresholds, useUpdateThreshold } from "@/hooks/useThresholds";
import { useToast } from "@/hooks/useToast";

export function SettingsPage() {
  const { toast } = useToast();
  const thresholdsQuery = useThresholds();
  const updateThreshold = useUpdateThreshold();
  const simStatusQuery = useSimulatorStatus();
  const applyScenario = useApplySimulatorScenario();

  const [selectedScenario, setSelectedScenario] = useState<string>("normal");
  const [editTarget, setEditTarget] = useState<ThresholdItem | null>(null);
  const [warnVal, setWarnVal] = useState<string>("");
  const [alarmVal, setAlarmVal] = useState<string>("");
  const [hysteresisVal, setHysteresisVal] = useState<string>("");
  const [onDelayVal, setOnDelayVal] = useState<string>("");
  const [updatedBy, setUpdatedBy] = useState<string>("engineer-1");
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (simStatusQuery.data?.active_scenario) {
      setSelectedScenario(simStatusQuery.data.active_scenario);
    }
  }, [simStatusQuery.data?.active_scenario]);

  const openEdit = (item: ThresholdItem) => {
    setEditTarget(item);
    setWarnVal(item.warning_value !== null ? String(item.warning_value) : "");
    setAlarmVal(item.alarm_value !== null ? String(item.alarm_value) : "");
    setHysteresisVal(
      item.hysteresis !== null && item.hysteresis !== undefined
        ? String(item.hysteresis)
        : ""
    );
    setOnDelayVal(
      item.on_delay_s !== null && item.on_delay_s !== undefined
        ? String(item.on_delay_s)
        : ""
    );
    setValidationError(null);
  };

  const handleSaveThreshold = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;

    if (ENV.USE_MOCK) {
      toast({
        variant: "warning",
        title: "Requires live backend",
        description:
          "Threshold edits are rejected in frontend mock mode. Connect the FastAPI backend to persist threshold changes.",
      });
      return;
    }

    const parsedWarn = warnVal === "" ? null : Number(warnVal);
    const parsedAlarm = alarmVal === "" ? null : Number(alarmVal);
    const parsedHyst = hysteresisVal === "" ? null : Number(hysteresisVal);
    const parsedDelay = onDelayVal === "" ? null : Number(onDelayVal);

    if (
      (parsedWarn !== null && Number.isNaN(parsedWarn)) ||
      (parsedAlarm !== null && Number.isNaN(parsedAlarm))
    ) {
      setValidationError("Warning and alarm limits must be valid numbers.");
      return;
    }

    if (parsedWarn !== null && parsedAlarm !== null) {
      if (editTarget.comparison === "below" && !(parsedWarn > parsedAlarm)) {
        setValidationError(
          'For "below" comparison, warning threshold must be strictly greater than alarm threshold (warning > alarm).'
        );
        return;
      }
      if (editTarget.comparison === "above" && !(parsedWarn < parsedAlarm)) {
        setValidationError(
          'For "above" comparison, warning threshold must be strictly less than alarm threshold (warning < alarm).'
        );
        return;
      }
    }

    setValidationError(null);
    try {
      await updateThreshold.mutateAsync({
        sensorId: editTarget.sensor_id,
        payload: {
          warning_value: parsedWarn,
          alarm_value: parsedAlarm,
          hysteresis: parsedHyst,
          on_delay_s: parsedDelay,
          updated_by: updatedBy.trim() || "engineer-1",
        },
      });
      setEditTarget(null);
    } catch {
      // handled by mutation toast
    }
  };

  return (
    <div className="space-y-5">
      {/* Thresholds Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Configured Sensor Thresholds</span>
          </CardTitle>
          <CardDescription>
            Actual limits depend on the CNC make/model/builder. Do not apply
            example values to a real machine without authorization.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {thresholdsQuery.isLoading ? (
            <PanelSkeleton rows={5} className="border-0 shadow-none" />
          ) : thresholdsQuery.isError ? (
            <ErrorState
              title="Failed to load thresholds"
              error={thresholdsQuery.error}
              onRetry={() => thresholdsQuery.refetch()}
            />
          ) : (thresholdsQuery.data?.items ?? []).length === 0 ? (
            <EmptyState title="No threshold configurations returned" />
          ) : (
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-3">Sensor</th>
                  <th className="py-2 pr-3">Comparison</th>
                  <th className="py-2 pr-3">Warning</th>
                  <th className="py-2 pr-3">Alarm</th>
                  <th className="py-2 pr-3">Hysteresis</th>
                  <th className="py-2 pr-3">On-Delay</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {thresholdsQuery.data!.items.map((item) => (
                  <tr key={item.sensor_id} className="border-b border-border/60">
                    <td className="py-2.5 pr-3">
                      <p className="font-medium text-foreground">{item.name}</p>
                      <p className="font-mono text-[11px] text-muted-foreground">
                        {item.sensor_id}
                      </p>
                    </td>
                    <td className="py-2.5 pr-3 font-mono">{item.comparison}</td>
                    <td className="py-2.5 pr-3 font-mono">
                      {item.warning_value !== null
                        ? `${item.warning_value} ${item.unit ?? ""}`
                        : "--"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">
                      {item.alarm_value !== null
                        ? `${item.alarm_value} ${item.unit ?? ""}`
                        : "--"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">
                      {item.hysteresis !== null && item.hysteresis !== undefined
                        ? `${item.hysteresis} ${item.unit ?? ""}`
                        : "--"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono">
                      {item.on_delay_s !== null && item.on_delay_s !== undefined
                        ? `${item.on_delay_s} s`
                        : "--"}
                    </td>
                    <td className="py-2.5 pr-3">
                      {item.is_example ? (
                        <Badge className="border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300">
                          Example value
                        </Badge>
                      ) : (
                        <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                          Configured
                        </Badge>
                      )}
                    </td>
                    <td className="py-2.5">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={item.kind === "switch"}
                        onClick={() => openEdit(item)}
                      >
                        <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
                        Edit
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {/* Demo Simulator Panel (visible only if GET /simulator/status succeeds) */}
      {simStatusQuery.isSuccess && (
        <Card className="border-amber-500/40">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Play className="h-4 w-4 text-amber-500" aria-hidden="true" />
                  <span>Demo Simulator Controls</span>
                </CardTitle>
                <CardDescription>
                  Demo only. Drives simulated readings.
                </CardDescription>
              </div>
              <Badge className="border-amber-500/40 bg-amber-500/15 text-amber-700 dark:text-amber-300">
                Active: {simStatusQuery.data.active_scenario}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-[240px] flex-1 max-w-sm">
                <label
                  htmlFor="sim-scenario"
                  className="mb-1 block text-xs font-medium text-foreground"
                >
                  Scenario
                </label>
                <Select
                  id="sim-scenario"
                  value={selectedScenario}
                  onChange={(e) => setSelectedScenario(e.target.value)}
                >
                  {SIMULATOR_SCENARIOS.map((sc) => (
                    <option key={sc.value} value={sc.value}>
                      {sc.label} ({sc.value})
                    </option>
                  ))}
                </Select>
              </div>
              <Button
                variant="warning"
                disabled={applyScenario.isPending}
                onClick={() => applyScenario.mutate(selectedScenario)}
              >
                {applyScenario.isPending ? "Applying..." : "Apply scenario"}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Read-only Environment / API Config */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Server className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Frontend Connection Settings (Read-Only)</span>
          </CardTitle>
          <CardDescription>
            Configured via Vite environment variables at build/runtime
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3 text-xs sm:grid-cols-2">
          <div className="rounded border border-border bg-muted/30 p-3">
            <p className="text-muted-foreground">VITE_USE_MOCK</p>
            <p className="mt-1 font-mono font-semibold text-foreground">
              {String(ENV.USE_MOCK)}
            </p>
          </div>
          <div className="rounded border border-border bg-muted/30 p-3">
            <p className="text-muted-foreground">VITE_API_BASE_URL</p>
            <p className="mt-1 break-all font-mono font-semibold text-foreground">
              {ENV.API_BASE_URL}
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Edit Threshold Modal */}
      <ModalDialog
        open={Boolean(editTarget)}
        onClose={() => setEditTarget(null)}
        title={editTarget ? `Edit Thresholds: ${editTarget.name}` : "Edit Threshold"}
        description="Actual limits depend on the CNC make/model/builder. Do not apply these to a real machine without authorization."
      >
        {editTarget && (
          <form onSubmit={handleSaveThreshold} className="space-y-4 text-xs">
            <div className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-amber-800 dark:text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
              <p>
                Actual limits depend on the CNC make/model/builder. Do not apply
                these to a real machine without authorization.
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="th-warn" className="mb-1 block font-medium">
                  Warning Value ({editTarget.unit ?? "unit"})
                </label>
                <Input
                  id="th-warn"
                  type="number"
                  step="any"
                  value={warnVal}
                  onChange={(e) => setWarnVal(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="th-alarm" className="mb-1 block font-medium">
                  Alarm Value ({editTarget.unit ?? "unit"})
                </label>
                <Input
                  id="th-alarm"
                  type="number"
                  step="any"
                  value={alarmVal}
                  onChange={(e) => setAlarmVal(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="th-hyst" className="mb-1 block font-medium">
                  Hysteresis
                </label>
                <Input
                  id="th-hyst"
                  type="number"
                  step="any"
                  value={hysteresisVal}
                  onChange={(e) => setHysteresisVal(e.target.value)}
                />
              </div>
              <div>
                <label htmlFor="th-delay" className="mb-1 block font-medium">
                  On-Delay (seconds)
                </label>
                <Input
                  id="th-delay"
                  type="number"
                  step="any"
                  value={onDelayVal}
                  onChange={(e) => setOnDelayVal(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label htmlFor="th-by" className="mb-1 block font-medium">
                Updated By
              </label>
              <Input
                id="th-by"
                value={updatedBy}
                onChange={(e) => setUpdatedBy(e.target.value)}
                required
              />
            </div>

            {validationError && (
              <p role="alert" className="font-medium text-red-500">
                {validationError}
              </p>
            )}

            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setEditTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={updateThreshold.isPending}>
                {updateThreshold.isPending ? "Saving..." : "Save Threshold"}
              </Button>
            </div>
          </form>
        )}
      </ModalDialog>
    </div>
  );
}

