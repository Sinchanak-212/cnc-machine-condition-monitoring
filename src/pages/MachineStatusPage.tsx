import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Cpu,
  OctagonAlert,
  RotateCcw,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { Alarm } from "@/api/types";
import {
  AcknowledgeAlarmDialog,
  ResetAlarmDialog,
} from "@/components/alarms/AlarmActionDialogs";
import { AlarmStateChip } from "@/components/alarms/AlarmStateChip";
import { MockRibbon } from "@/components/common/DataSourceBadge";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import { StatusBadge } from "@/components/common/StatusBadge";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/common/ui";
import { SignalChainExplainer } from "@/components/hmi/SignalChainExplainer";
import { useActiveAlarms } from "@/hooks/useActiveAlarms";
import { useMachineStatus } from "@/hooks/useMachineStatus";
import { cn, formatUtcTimestamp } from "@/lib/utils";

export function MachineStatusPage() {
  const [clock, setClock] = useState(() => new Date().toLocaleTimeString([], { hour12: false }));
  const [ackTarget, setAckTarget] = useState<Alarm | null>(null);
  const [resetTarget, setResetTarget] = useState<Alarm | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setClock(new Date().toLocaleTimeString([], { hour12: false }));
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const machineQuery = useMachineStatus();
  const activeAlarmsQuery = useActiveAlarms();

  const alarms = activeAlarmsQuery.data?.items ?? [];
  const primaryAlarm = alarms.find((a) => a.severity === "alarm") ?? alarms[0] ?? null;

  return (
    <div className="space-y-5">
      {/* HMI STATUS Header Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border-2 border-primary/40 bg-slate-900 px-4 py-2.5 text-slate-100 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="rounded bg-primary px-2.5 py-0.5 font-mono text-xs font-bold tracking-widest text-slate-950">
            STATUS
          </span>
          <span className="font-mono text-xs text-slate-300">
            HMI-INSPIRED VIEW (MONITORING ONLY — NOT A REAL PLC CONNECTION)
          </span>
        </div>
        <div className="flex items-center gap-3 font-mono text-sm font-semibold text-cyan-300">
          <span>{machineQuery.data?.machine_id ?? "CNC-MONITOR"}</span>
          <span>{clock}</span>
        </div>
      </div>

      {/* Large HMI Alarm Card */}
      {activeAlarmsQuery.isLoading ? (
        <PanelSkeleton rows={3} />
      ) : activeAlarmsQuery.isError ? (
        <ErrorState
          title="Unable to load HMI alarm status"
          error={activeAlarmsQuery.error}
          onRetry={() => activeAlarmsQuery.refetch()}
        />
      ) : primaryAlarm ? (
        <Card
          className={cn(
            "overflow-hidden border-2",
            primaryAlarm.severity === "alarm"
              ? "border-red-500/70"
              : "border-amber-500/70"
          )}
        >
          <div
            className={cn(
              "flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-white",
              primaryAlarm.severity === "alarm" ? "bg-red-600" : "bg-amber-600"
            )}
          >
            <div className="flex items-center gap-2 font-mono text-sm font-bold tracking-wider">
              <OctagonAlert className="h-5 w-5" aria-hidden="true" />
              <span>
                {primaryAlarm.severity === "alarm" ? "ALARM" : "WARNING"}{" "}
                {primaryAlarm.alarm_number}
              </span>
            </div>
            <div className="flex items-center gap-2">
              {primaryAlarm.source === "simulated" && (
                <MockRibbon className="bg-black/30 text-white border-white/40" />
              )}
              <span className="font-mono text-xs">
                Triggered: {formatUtcTimestamp(primaryAlarm.triggered_at)}
              </span>
            </div>
          </div>

          <CardContent className="space-y-4 p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-2">
                <h2 className="font-mono text-xl font-bold tracking-tight text-foreground sm:text-2xl">
                  {primaryAlarm.description}
                </h2>
                <p className="font-mono text-sm text-muted-foreground">
                  Required:{" "}
                  <span className="font-semibold text-foreground">
                    {primaryAlarm.threshold_value ?? "--"}{" "}
                    {primaryAlarm.unit ?? ""}
                  </span>{" "}
                  / Current:{" "}
                  <span className="font-semibold text-red-500 dark:text-red-400">
                    {primaryAlarm.measured_value ?? "--"}{" "}
                    {primaryAlarm.unit ?? ""}
                  </span>
                </p>
                {primaryAlarm.threshold_is_example && (
                  <Badge className="border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300">
                    Threshold is an example value
                  </Badge>
                )}
              </div>
              <AlarmStateChip alarm={primaryAlarm} />
            </div>

            {primaryAlarm.functions_affected_example && (
              <div className="rounded-md border border-border bg-muted/40 p-3 text-xs">
                <p className="font-semibold text-foreground">
                  Function affected (example, configurable, not machine-specific):
                </p>
                <p className="mt-1 text-muted-foreground">
                  {primaryAlarm.functions_affected_example}
                </p>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                variant="info"
                disabled={!primaryAlarm.can_acknowledge}
                onClick={() => setAckTarget(primaryAlarm)}
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                {primaryAlarm.acknowledged ? "ACKED" : "ACK"}
              </Button>

              <Link
                to={`/troubleshooting?alarm_code=${encodeURIComponent(
                  primaryAlarm.code
                )}`}
                className="inline-flex h-9 items-center justify-center gap-2 rounded-md border border-border bg-secondary px-3.5 text-sm font-medium text-secondary-foreground hover:bg-secondary/80 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <Wrench className="h-4 w-4" aria-hidden="true" />
                DETAILS
              </Link>

              <span
                title={
                  !primaryAlarm.can_reset
                    ? primaryAlarm.reset_blocked_reason ??
                      "Fault condition must be cleared and acknowledged before reset."
                    : "Reset monitoring alarm record"
                }
              >
                <Button
                  className="bg-emerald-600 text-white hover:bg-emerald-500"
                  disabled={!primaryAlarm.can_reset}
                  onClick={() => setResetTarget(primaryAlarm)}
                >
                  <RotateCcw className="h-4 w-4" aria-hidden="true" />
                  RESET
                </Button>
              </span>
            </div>
            <p className="text-[11px] text-muted-foreground">
              ACK / RESET affect this monitoring UI&apos;s alarm records only. No
              start, stop, jog, or interlock bypass controls exist in this
              application.
            </p>
          </CardContent>
        </Card>
      ) : (
        <Card className="border-emerald-500/40">
          <div className="flex items-center gap-2 bg-emerald-600 px-4 py-2 font-mono text-sm font-bold text-white">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            <span>STATUS NORMAL — NO ACTIVE HMI ALARMS</span>
          </div>
          <CardContent className="p-4 text-xs text-muted-foreground">
            All monitored threshold alarms are currently clear.
          </CardContent>
        </Card>
      )}

      {/* Multiple Active Alarms Table */}
      {alarms.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Active Alarms Queue ({alarms.length})</CardTitle>
            <CardDescription>
              All currently active or awaiting-reset alarm records
            </CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-3">Number</th>
                  <th className="py-2 pr-3">Description</th>
                  <th className="py-2 pr-3">Current / Required</th>
                  <th className="py-2 pr-3">Lifecycle</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {alarms.map((alm) => (
                  <tr key={alm.alarm_id} className="border-b border-border/60">
                    <td className="py-2.5 pr-3 font-mono font-bold">
                      {alm.alarm_number}
                    </td>
                    <td className="py-2.5 pr-3 font-semibold">{alm.description}</td>
                    <td className="py-2.5 pr-3 font-mono">
                      {alm.measured_value ?? "--"} {alm.unit ?? ""} /{" "}
                      {alm.threshold_value ?? "--"} {alm.unit ?? ""}
                    </td>
                    <td className="py-2.5 pr-3">
                      <AlarmStateChip alarm={alm} />
                    </td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          size="sm"
                          variant="info"
                          disabled={!alm.can_acknowledge}
                          onClick={() => setAckTarget(alm)}
                        >
                          ACK
                        </Button>
                        <Link
                          to={`/troubleshooting?alarm_code=${encodeURIComponent(
                            alm.code
                          )}`}
                          className="inline-flex h-8 items-center rounded-md border border-border px-2.5 text-xs font-medium hover:bg-secondary"
                        >
                          DETAILS
                        </Link>
                        <span
                          title={
                            !alm.can_reset
                              ? alm.reset_blocked_reason ?? "Reset blocked"
                              : "Reset alarm record"
                          }
                        >
                          <Button
                            size="sm"
                            className="bg-emerald-600 text-white hover:bg-emerald-500"
                            disabled={!alm.can_reset}
                            onClick={() => setResetTarget(alm)}
                          >
                            RESET
                          </Button>
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Digital Signal Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Digital Input Status Table</span>
          </CardTitle>
          <CardDescription>
            Input polarity varies by machine; confirm from electrical drawings
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {machineQuery.isLoading ? (
            <PanelSkeleton rows={3} className="border-0 shadow-none" />
          ) : machineQuery.isError ? (
            <ErrorState
              title="Unable to load discrete signals"
              error={machineQuery.error}
              onRetry={() => machineQuery.refetch()}
            />
          ) : (machineQuery.data?.discrete_signals ?? []).length === 0 ? (
            <EmptyState title="No discrete signals reported" />
          ) : (
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  <th className="py-2 pr-3">Sensor Name</th>
                  <th className="py-2 pr-3">PLC Address (Example)</th>
                  <th className="py-2 pr-3">Raw Bit</th>
                  <th className="py-2 pr-3">Healthy State (API)</th>
                  <th className="py-2 pr-3">Interpreted State</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {machineQuery.data!.discrete_signals.map((sig) => (
                  <tr key={sig.sensor_id} className="border-b border-border/60">
                    <td className="py-2.5 pr-3 font-medium text-foreground">
                      {sig.name}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                      {sig.plc_address_example}
                    </td>
                    <td className="py-2.5 pr-3 font-mono font-bold">
                      {sig.raw_bit !== null ? sig.raw_bit : "--"}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                      {sig.healthy_state}
                    </td>
                    <td className="py-2.5 pr-3 font-mono font-semibold text-foreground">
                      {sig.interpreted_state}
                    </td>
                    <td className="py-2.5">
                      <StatusBadge status={sig.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {/* Static Explainer Strip */}
      <SignalChainExplainer />

      <AcknowledgeAlarmDialog
        alarm={ackTarget}
        open={Boolean(ackTarget)}
        onClose={() => setAckTarget(null)}
      />
      <ResetAlarmDialog
        alarm={resetTarget}
        open={Boolean(resetTarget)}
        onClose={() => setResetTarget(null)}
      />
    </div>
  );
}

