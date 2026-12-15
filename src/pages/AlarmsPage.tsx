import { useState } from "react";
import {
  CheckCircle2,
  Download,
  Info,
  Printer,
  RotateCcw,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { Alarm, AlarmHistoryFilters } from "@/api/types";
import {
  AcknowledgeAlarmDialog,
  ResetAlarmDialog,
} from "@/components/alarms/AlarmActionDialogs";
import { AlarmStateChip } from "@/components/alarms/AlarmStateChip";
import { DataSourceBadge } from "@/components/common/DataSourceBadge";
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
  Drawer,
  Input,
  Select,
} from "@/components/common/ui";
import { ALARM_DEFINITIONS } from "@/config/alarms";
import { useActiveAlarms } from "@/hooks/useActiveAlarms";
import { useAlarmHistory } from "@/hooks/useAlarmHistory";
import { cn, escapeCsvCell, formatUtcTimestamp } from "@/lib/utils";

const DEMONSTRATION_ALARM_CODE = "DEMO_HIGH_SPINDLE_VIBRATION";

function isDemonstrationAlarm(alarm: Alarm): boolean {
  return alarm.code === DEMONSTRATION_ALARM_CODE;
}

function alarmSourceLabel(alarm: Alarm): string {
  return isDemonstrationAlarm(alarm)
    ? "Manual demonstration record"
    : alarm.source;
}

export function AlarmsPage() {
  const [tab, setTab] = useState<"active" | "history">("active");
  const [ackTarget, setAckTarget] = useState<Alarm | null>(null);
  const [resetTarget, setResetTarget] = useState<Alarm | null>(null);
  const [drawerAlarm, setDrawerAlarm] = useState<Alarm | null>(null);

  const [filters, setFilters] = useState<AlarmHistoryFilters>({
    from: "",
    to: "",
    code: "",
    severity: "",
    acknowledged: "",
    reset: "",
    page: 1,
    page_size: 10,
  });

  const activeAlarmsQuery = useActiveAlarms();
  const historyQuery = useAlarmHistory(filters);

  const exportCsv = () => {
    const rows = historyQuery.data?.items ?? [];
    const headers = [
      "Alarm Number",
      "Code",
      "Description",
      "Severity",
      "Measured Value",
      "Configured Threshold",
      "Unit",
      "Triggered At",
      "Cleared At",
      "Acknowledged",
      "Acknowledged By",
      "Acknowledged At",
      "Reset",
      "Reset By",
      "Reset At",
      "Source",
    ];
    const csvLines = [
      headers.map(escapeCsvCell).join(","),
      ...rows.map((r) =>
        [
          r.alarm_number,
          r.code,
          r.description,
          r.severity,
          r.measured_value,
          r.threshold_value,
          r.unit,
          r.triggered_at,
          r.cleared_at,
          r.acknowledged,
          r.acknowledged_by,
          r.acknowledged_at,
          r.reset,
          r.reset_by,
          r.reset_at,
          alarmSourceLabel(r),
        ]
          .map(escapeCsvCell)
          .join(",")
      ),
    ];
    const blob = new Blob([csvLines.join("\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `cnc-alarm-history-page-${filters.page ?? 1}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const totalPages = Math.max(
    1,
    Math.ceil(
      (historyQuery.data?.total ?? 0) / (historyQuery.data?.page_size ?? 10)
    )
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-md border border-border bg-card p-1 no-print">
          <button
            type="button"
            onClick={() => setTab("active")}
            className={cn(
              "rounded px-3 py-1.5 text-xs font-semibold transition-colors",
              tab === "active"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            Active ({activeAlarmsQuery.data?.total ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setTab("history")}
            className={cn(
              "rounded px-3 py-1.5 text-xs font-semibold transition-colors",
              tab === "history"
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            History
          </button>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => window.print()}
          data-print-hide="true"
        >
          <Printer className="h-3.5 w-3.5" aria-hidden="true" />
          Print Alarms
        </Button>
      </div>

      <div className="flex items-start gap-2 rounded-lg border border-blue-500/30 bg-blue-500/5 p-3 text-xs text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-500" aria-hidden="true" />
        <p>
          Acknowledge/Reset here affect this monitoring system&apos;s alarm
          records only. They do not control a machine. Acknowledge records
          operator awareness; Reset is permitted by the backend only after the
          fault condition is cleared and acknowledged.
        </p>
      </div>

      {tab === "active" ? (
        activeAlarmsQuery.isLoading ? (
          <PanelSkeleton rows={4} />
        ) : activeAlarmsQuery.isError ? (
          <ErrorState
            title="Failed to load active alarms"
            error={activeAlarmsQuery.error}
            onRetry={() => activeAlarmsQuery.refetch()}
          />
        ) : (activeAlarmsQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            title="No active alarms"
            description="No alarm conditions are currently present. Cleared records awaiting acknowledgement or reset remain in History."
          />
        ) : (
          <div className="space-y-3">
            {activeAlarmsQuery.data!.items.map((alarm) => (
              <Card
                key={alarm.alarm_id}
                className={cn(
                  alarm.severity === "alarm"
                    ? "border-red-500/40"
                    : "border-amber-500/40"
                )}
              >
                <CardContent className="flex flex-col justify-between gap-4 p-4 lg:flex-row lg:items-center">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <DataSourceBadge source={alarm.source} />
                      {isDemonstrationAlarm(alarm) && (
                        <Badge className="border-blue-500/40 bg-blue-500/10 text-blue-700 dark:text-blue-300">
                          Manual demonstration record
                        </Badge>
                      )}
                      <span className="font-mono text-xs font-bold text-foreground">
                        {alarm.alarm_number}
                      </span>
                      <StatusBadge
                        status={alarm.severity === "alarm" ? "alarm" : "warning"}
                        labelOverride={
                          isDemonstrationAlarm(alarm) ? "High" : undefined
                        }
                      />
                      <AlarmStateChip alarm={alarm} />
                      {alarm.threshold_is_example && (
                        <Badge className="border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300">
                          Threshold is an example value
                        </Badge>
                      )}
                    </div>

                    <h3 className="text-sm font-bold text-foreground">
                      {alarm.description}
                    </h3>
                    {isDemonstrationAlarm(alarm) && (
                      <p className="text-xs text-muted-foreground">
                        Machine: CNC-01 · Alarm: Demonstration High Spindle Vibration
                      </p>
                    )}

                    <div className="flex flex-wrap gap-x-5 gap-y-1 font-mono text-xs text-muted-foreground">
                      <span>
                        Measured:{" "}
                        <strong className="text-foreground">
                          {alarm.measured_value ?? "--"} {alarm.unit ?? ""}
                        </strong>
                      </span>
                      <span>
                        Threshold:{" "}
                        <strong className="text-foreground">
                          {alarm.threshold_value ?? "--"} {alarm.unit ?? ""}
                        </strong>
                      </span>
                      <span>
                        Triggered: {formatUtcTimestamp(alarm.triggered_at)}
                      </span>
                    </div>

                    {!alarm.can_reset && alarm.reset_blocked_reason && (
                      <p className="text-[11px] text-amber-600 dark:text-amber-400">
                        Reset blocked: {alarm.reset_blocked_reason}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-3 shrink-0 no-print">
                    <Button
                      variant="info"
                      size="sm"
                      disabled={!alarm.can_acknowledge}
                      onClick={() => setAckTarget(alarm)}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      {alarm.acknowledged ? "Acknowledged" : "Acknowledge"}
                    </Button>

                    <span
                      title={
                        !alarm.can_reset
                          ? alarm.reset_blocked_reason ??
                            "Fault condition must be cleared and acknowledged before reset."
                          : "Reset alarm record"
                      }
                    >
                      <Button
                        size="sm"
                        className="bg-emerald-600 text-white hover:bg-emerald-500"
                        disabled={!alarm.can_reset}
                        onClick={() => setResetTarget(alarm)}
                      >
                        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                        Reset
                      </Button>
                    </span>

                    <Link
                      to={`/troubleshooting?alarm_code=${encodeURIComponent(
                        alarm.code
                      )}`}
                      className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border px-2.5 text-xs font-medium hover:bg-secondary"
                    >
                      <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
                      Troubleshooting
                    </Link>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )
      ) : (
        <div className="space-y-4">
          <Card className="no-print">
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>History Filters</CardTitle>
                  <CardDescription>
                    Filter historical alarm audit records
                  </CardDescription>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={exportCsv}
                  disabled={(historyQuery.data?.items ?? []).length === 0}
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Export CSV
                </Button>
              </div>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
              <div>
                <label htmlFor="hist-from" className="mb-1 block text-[11px] text-muted-foreground">
                  From (ISO/Date)
                </label>
                <Input
                  id="hist-from"
                  type="date"
                  value={filters.from ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, from: e.target.value, page: 1 }))
                  }
                />
              </div>
              <div>
                <label htmlFor="hist-to" className="mb-1 block text-[11px] text-muted-foreground">
                  To (ISO/Date)
                </label>
                <Input
                  id="hist-to"
                  type="date"
                  value={filters.to ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, to: e.target.value, page: 1 }))
                  }
                />
              </div>
              <div>
                <label htmlFor="hist-code" className="mb-1 block text-[11px] text-muted-foreground">
                  Alarm Code
                </label>
                <Select
                  id="hist-code"
                  value={filters.code ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({ ...f, code: e.target.value, page: 1 }))
                  }
                >
                  <option value="">All Codes</option>
                  {ALARM_DEFINITIONS.map((d) => (
                    <option key={d.code} value={d.code}>
                      {d.exactText}
                    </option>
                  ))}
                </Select>
              </div>
              <div>
                <label htmlFor="hist-severity" className="mb-1 block text-[11px] text-muted-foreground">
                  Severity
                </label>
                <Select
                  id="hist-severity"
                  value={filters.severity ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      severity: e.target.value as AlarmHistoryFilters["severity"],
                      page: 1,
                    }))
                  }
                >
                  <option value="">All</option>
                  <option value="alarm">Alarm</option>
                  <option value="warning">Warning</option>
                </Select>
              </div>
              <div>
                <label htmlFor="hist-ack" className="mb-1 block text-[11px] text-muted-foreground">
                  Acknowledged
                </label>
                <Select
                  id="hist-ack"
                  value={filters.acknowledged ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      acknowledged:
                        e.target.value as AlarmHistoryFilters["acknowledged"],
                      page: 1,
                    }))
                  }
                >
                  <option value="">Any</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </Select>
              </div>
              <div>
                <label htmlFor="hist-reset" className="mb-1 block text-[11px] text-muted-foreground">
                  Reset
                </label>
                <Select
                  id="hist-reset"
                  value={filters.reset ?? ""}
                  onChange={(e) =>
                    setFilters((f) => ({
                      ...f,
                      reset: e.target.value as AlarmHistoryFilters["reset"],
                      page: 1,
                    }))
                  }
                >
                  <option value="">Any</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </Select>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardContent className="overflow-x-auto p-4">
              {historyQuery.isLoading ? (
                <PanelSkeleton rows={5} className="border-0 shadow-none" />
              ) : historyQuery.isError ? (
                <ErrorState
                  title="Failed to load alarm history"
                  error={historyQuery.error}
                  onRetry={() => historyQuery.refetch()}
                />
              ) : (historyQuery.data?.items ?? []).length === 0 ? (
                <EmptyState
                  title="No matching alarm history"
                  description="Adjust the filter criteria or wait for alarm events."
                />
              ) : (
                <>
                  <table className="w-full border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-border text-left text-muted-foreground">
                        <th className="py-2 pr-3">Description</th>
                        <th className="py-2 pr-3">Timestamp</th>
                        <th className="py-2 pr-3">Reading</th>
                        <th className="py-2 pr-3">Threshold</th>
                        <th className="py-2 pr-3">Severity</th>
                        <th className="py-2 pr-3">Condition</th>
                        <th className="py-2 pr-3">Acknowledged</th>
                        <th className="py-2 pr-3">Reset</th>
                        <th className="py-2">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {historyQuery.data!.items.map((row) => (
                        <tr
                          key={row.alarm_id}
                          onClick={() => setDrawerAlarm(row)}
                          className="cursor-pointer border-b border-border/60 hover:bg-muted/40"
                        >
                          <td className="py-2.5 pr-3 font-semibold text-foreground">
                            {row.description}
                          </td>
                          <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                            {formatUtcTimestamp(row.triggered_at)}
                          </td>
                          <td className="py-2.5 pr-3 font-mono">
                            {row.measured_value ?? "--"} {row.unit ?? ""}
                          </td>
                          <td className="py-2.5 pr-3 font-mono">
                            {row.threshold_value ?? "--"} {row.unit ?? ""}
                          </td>
                          <td className="py-2.5 pr-3">
                            <StatusBadge
                              status={row.severity === "alarm" ? "alarm" : "warning"}
                              labelOverride={
                                isDemonstrationAlarm(row) ? "High" : undefined
                              }
                            />
                          </td>
                          <td className="py-2.5 pr-3 text-muted-foreground">
                            {row.condition_present ? "Present" : "Cleared"}
                          </td>
                          <td className="py-2.5 pr-3 text-muted-foreground">
                            {row.acknowledged
                              ? `${row.acknowledged_by ?? "operator"} (${formatUtcTimestamp(
                                  row.acknowledged_at
                                )})`
                              : "No"}
                          </td>
                          <td className="py-2.5 pr-3 text-muted-foreground">
                            {row.reset
                              ? `${row.reset_by ?? "operator"} (${formatUtcTimestamp(
                                  row.reset_at
                                )})`
                              : "No"}
                          </td>
                          <td className="py-2.5 font-mono text-muted-foreground">
                            {alarmSourceLabel(row)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>

                  <div className="mt-4 flex items-center justify-between text-xs text-muted-foreground no-print">
                    <span>
                      Page {historyQuery.data!.page} of {totalPages} (
                      {historyQuery.data!.total} records)
                    </span>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={(filters.page ?? 1) <= 1}
                        onClick={() =>
                          setFilters((f) => ({
                            ...f,
                            page: Math.max(1, (f.page ?? 1) - 1),
                          }))
                        }
                      >
                        Previous
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={(filters.page ?? 1) >= totalPages}
                        onClick={() =>
                          setFilters((f) => ({
                            ...f,
                            page: (f.page ?? 1) + 1,
                          }))
                        }
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      <Drawer
        open={Boolean(drawerAlarm)}
        onClose={() => setDrawerAlarm(null)}
        title={
          drawerAlarm
            ? `Audit Trail: ${drawerAlarm.alarm_number}`
            : "Alarm Audit Trail"
        }
      >
        {drawerAlarm && (
          <div className="space-y-4 text-xs">
            <div className="space-y-1">
              <p className="text-sm font-bold text-foreground">
                {drawerAlarm.description}
              </p>
              {isDemonstrationAlarm(drawerAlarm) && (
                <p className="text-muted-foreground">
                  Machine: CNC-01 · Alarm: Demonstration High Spindle Vibration
                </p>
              )}
              <AlarmStateChip alarm={drawerAlarm} />
            </div>

            <dl className="space-y-2 rounded-md border border-border bg-muted/30 p-3">
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Sensor ID</dt>
                <dd className="font-mono text-foreground">{drawerAlarm.sensor_id}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Reading / Limit</dt>
                <dd className="font-mono text-foreground">
                  {drawerAlarm.measured_value ?? "--"} /{" "}
                  {drawerAlarm.threshold_value ?? "--"} {drawerAlarm.unit ?? ""}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Triggered</dt>
                <dd className="font-mono">{formatUtcTimestamp(drawerAlarm.triggered_at)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Cleared</dt>
                <dd className="font-mono">{formatUtcTimestamp(drawerAlarm.cleared_at)}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Acknowledged</dt>
                <dd className="font-mono">
                  {drawerAlarm.acknowledged
                    ? `${drawerAlarm.acknowledged_by ?? "unknown"} @ ${formatUtcTimestamp(
                        drawerAlarm.acknowledged_at
                      )}`
                    : "Pending"}
                </dd>
              </div>
              {drawerAlarm.acknowledge_note && (
                <div>
                  <dt className="text-muted-foreground">Ack Note</dt>
                  <dd className="mt-0.5 text-foreground">{drawerAlarm.acknowledge_note}</dd>
                </div>
              )}
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Reset</dt>
                <dd className="font-mono">
                  {drawerAlarm.reset
                    ? `${drawerAlarm.reset_by ?? "unknown"} @ ${formatUtcTimestamp(
                        drawerAlarm.reset_at
                      )}`
                    : "Not reset"}
                </dd>
              </div>
              {drawerAlarm.reset_note && (
                <div>
                  <dt className="text-muted-foreground">Reset Note</dt>
                  <dd className="mt-0.5 text-foreground">{drawerAlarm.reset_note}</dd>
                </div>
              )}
              <div className="flex justify-between gap-2">
                <dt className="text-muted-foreground">Data Source</dt>
                <dd className="font-mono">{alarmSourceLabel(drawerAlarm)}</dd>
              </div>
            </dl>
            {!drawerAlarm.reset && (
              <div className="flex justify-end gap-2">
                <Button
                  size="sm"
                  variant="info"
                  disabled={!drawerAlarm.can_acknowledge}
                  onClick={() => setAckTarget(drawerAlarm)}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  Acknowledge
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!drawerAlarm.can_reset}
                  onClick={() => setResetTarget(drawerAlarm)}
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Reset
                </Button>
              </div>
            )}
          </div>
        )}
      </Drawer>

      <AcknowledgeAlarmDialog
        alarm={ackTarget}
        open={Boolean(ackTarget)}
        onClose={() => {
          setAckTarget(null);
          setDrawerAlarm(null);
        }}
      />
      <ResetAlarmDialog
        alarm={resetTarget}
        open={Boolean(resetTarget)}
        onClose={() => {
          setResetTarget(null);
          setDrawerAlarm(null);
        }}
      />
    </div>
  );
}

