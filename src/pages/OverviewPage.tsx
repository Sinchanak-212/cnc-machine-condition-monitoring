import { useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckCircle2,
  Info,
  OctagonAlert,
  Printer,
  RotateCcw,
  Terminal,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { Alarm, EventItem } from "@/api/types";
import { AcknowledgeAlarmDialog } from "@/components/alarms/AlarmActionDialogs";
import { AlarmStateChip } from "@/components/alarms/AlarmStateChip";
import { DataSourceBadge } from "@/components/common/DataSourceBadge";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import { StatusBadge, StatusLed } from "@/components/common/StatusBadge";
import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/common/ui";
import { SensorSummaryCard } from "@/components/dashboard/SensorSummaryCard";
import { PROJECT_TITLE } from "@/config/constants";
import { useActiveAlarms } from "@/hooks/useActiveAlarms";
import { useEvents } from "@/hooks/useEvents";
import { useMachineStatus } from "@/hooks/useMachineStatus";
import { useSensors } from "@/hooks/useSensors";
import { useSensorsCurrent } from "@/hooks/useSensorsCurrent";
import { formatShortTime, formatUtcTimestamp } from "@/lib/utils";

function EventTypeIcon({ type }: { type: EventItem["type"] }) {
  switch (type) {
    case "alarm":
      return <OctagonAlert className="h-4 w-4 text-red-500" aria-hidden="true" />;
    case "warning":
      return <AlertTriangle className="h-4 w-4 text-amber-500" aria-hidden="true" />;
    case "ack":
      return <CheckCircle2 className="h-4 w-4 text-blue-500" aria-hidden="true" />;
    case "reset":
      return <RotateCcw className="h-4 w-4 text-emerald-500" aria-hidden="true" />;
    case "system":
      return <Terminal className="h-4 w-4 text-primary" aria-hidden="true" />;
    default:
      return <Info className="h-4 w-4 text-muted-foreground" aria-hidden="true" />;
  }
}

export function OverviewPage() {
  const [ackTarget, setAckTarget] = useState<Alarm | null>(null);

  const machineQuery = useMachineStatus();
  const sensorsMetaQuery = useSensors();
  const sensorsCurrentQuery = useSensorsCurrent();
  const activeAlarmsQuery = useActiveAlarms();
  const eventsQuery = useEvents(15);

  const metaById = useMemo(() => {
    const map = new Map<string, NonNullable<typeof sensorsMetaQuery.data>["items"][number]>();
    for (const item of sensorsMetaQuery.data?.items ?? []) {
      map.set(item.sensor_id, item);
    }
    return map;
  }, [sensorsMetaQuery.data?.items]);

  const topAlarms = (activeAlarmsQuery.data?.items ?? []).slice(0, 5);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-primary">
            Monitoring Prototype
          </p>
          <h2 className="text-base font-semibold text-foreground sm:text-lg">
            {PROJECT_TITLE}
          </h2>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => window.print()}
          data-print-hide="true"
        >
          <Printer className="h-3.5 w-3.5" aria-hidden="true" />
          Print Overview
        </Button>
      </div>

      {/* Machine Status & Counters */}
      {machineQuery.isLoading ? (
        <PanelSkeleton rows={3} />
      ) : machineQuery.isError ? (
        <ErrorState
          title="Failed to load machine status"
          error={machineQuery.error}
          onRetry={() => machineQuery.refetch()}
        />
      ) : machineQuery.data ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <StatusLed status={machineQuery.data.overall} size="lg" />
                      <span>Overall Condition Status</span>
                    </CardTitle>
                    <CardDescription className="font-mono">
                      Machine ID: {machineQuery.data.machine_id} | As of{" "}
                      {formatUtcTimestamp(machineQuery.data.as_of)}
                    </CardDescription>
                  </div>
                  <StatusBadge status={machineQuery.data.overall} />
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <p className="rounded-md border border-border bg-muted/40 p-2.5 text-xs text-muted-foreground">
                  {machineQuery.data.note}
                </p>

                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Subsystem Indicators
                  </p>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-7">
                    {machineQuery.data.subsystems.map((sub) => (
                      <div
                        key={sub.key}
                        className="flex flex-col justify-between gap-1.5 rounded-md border border-border bg-background/60 p-2.5"
                      >
                        <span className="truncate text-xs font-medium text-foreground">
                          {sub.label}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <StatusLed status={sub.status} size="sm" />
                          <StatusBadge
                            status={sub.status}
                            className="border-0 bg-transparent px-0 py-0 text-[11px]"
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </CardContent>
            </Card>

            <div className="grid grid-cols-2 gap-3">
              <Card>
                <CardContent className="flex h-full flex-col justify-between p-4">
                  <span className="text-xs text-muted-foreground">
                    Active Alarms
                  </span>
                  <span className="mt-2 font-mono text-3xl font-bold text-red-500 dark:text-red-400">
                    {machineQuery.data.counts.active_alarms}
                  </span>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="flex h-full flex-col justify-between p-4">
                  <span className="text-xs text-muted-foreground">
                    Active Warnings
                  </span>
                  <span className="mt-2 font-mono text-3xl font-bold text-amber-500 dark:text-amber-400">
                    {machineQuery.data.counts.active_warnings}
                  </span>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="flex h-full flex-col justify-between p-4">
                  <span className="text-xs text-muted-foreground">
                    Unacknowledged
                  </span>
                  <span className="mt-2 font-mono text-3xl font-bold text-foreground">
                    {machineQuery.data.counts.unacknowledged}
                  </span>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="flex h-full flex-col justify-between p-4">
                  <span className="text-xs text-muted-foreground">
                    Awaiting Reset
                  </span>
                  <span className="mt-2 font-mono text-3xl font-bold text-emerald-500 dark:text-emerald-400">
                    {machineQuery.data.counts.awaiting_reset}
                  </span>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      ) : null}

      {/* Sensor Summary Grid */}
      <section aria-label="Sensor summaries" className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-foreground">
            <Activity className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Monitored Signals</span>
          </h3>
          <Link
            to="/sensors"
            className="text-xs font-medium text-primary hover:underline"
          >
            View detailed charts
          </Link>
        </div>

        {sensorsCurrentQuery.isLoading ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {Array.from({ length: 5 }).map((_, idx) => (
              <PanelSkeleton key={idx} rows={2} />
            ))}
          </div>
        ) : sensorsCurrentQuery.isError ? (
          <ErrorState
            title="Failed to load sensor readings"
            error={sensorsCurrentQuery.error}
            onRetry={() => sensorsCurrentQuery.refetch()}
          />
        ) : (sensorsCurrentQuery.data?.items ?? []).length === 0 ? (
          <EmptyState
            title="No sensors reported"
            description="The backend returned an empty sensor list."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            {sensorsCurrentQuery.data!.items.map((sensor) => (
              <SensorSummaryCard
                key={sensor.sensor_id}
                sensor={sensor}
                meta={metaById.get(sensor.sensor_id)}
              />
            ))}
          </div>
        )}
      </section>

      {/* Active Alarms & Events Feed */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-primary" aria-hidden="true" />
                <span>Active Alarms (Top 5)</span>
              </CardTitle>
              <CardDescription>
                Acknowledge marks operator awareness; Reset requires cleared fault.
              </CardDescription>
            </div>
            <Link
              to="/alarms"
              className="text-xs font-medium text-primary hover:underline"
            >
              Manage all
            </Link>
          </CardHeader>
          <CardContent>
            {activeAlarmsQuery.isLoading ? (
              <PanelSkeleton rows={3} className="border-0 shadow-none" />
            ) : activeAlarmsQuery.isError ? (
              <ErrorState
                title="Failed to load active alarms"
                error={activeAlarmsQuery.error}
                onRetry={() => activeAlarmsQuery.refetch()}
              />
            ) : topAlarms.length === 0 ? (
              <EmptyState
                title="No active alarms"
                description="All monitored rule-based conditions are currently clear."
              />
            ) : (
              <div className="space-y-2.5">
                {topAlarms.map((alarm) => (
                  <div
                    key={alarm.alarm_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-background/60 p-3"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <DataSourceBadge source={alarm.source} />
                        <span className="font-mono text-xs font-bold text-foreground">
                          {alarm.alarm_number}
                        </span>
                        <StatusBadge
                          status={alarm.severity === "alarm" ? "alarm" : "warning"}
                        />
                        <AlarmStateChip alarm={alarm} />
                      </div>
                      <p className="text-xs font-semibold text-foreground">
                        {alarm.description}
                      </p>
                      <p className="font-mono text-[11px] text-muted-foreground">
                        Measured: {alarm.measured_value ?? "--"} {alarm.unit ?? ""}{" "}
                        | Limit: {alarm.threshold_value ?? "--"} {alarm.unit ?? ""}
                      </p>
                    </div>

                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="info"
                        disabled={!alarm.can_acknowledge}
                        onClick={() => setAckTarget(alarm)}
                      >
                        {alarm.acknowledged ? "ACKED" : "ACK"}
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Events Feed</CardTitle>
            <CardDescription>Newest monitoring and alarm events first</CardDescription>
          </CardHeader>
          <CardContent>
            {eventsQuery.isLoading ? (
              <PanelSkeleton rows={4} className="border-0 shadow-none" />
            ) : eventsQuery.isError ? (
              <ErrorState
                title="Failed to load events"
                error={eventsQuery.error}
                onRetry={() => eventsQuery.refetch()}
              />
            ) : (eventsQuery.data?.items ?? []).length === 0 ? (
              <EmptyState
                title="No recent events"
                description="Events will appear as sensor alarms or operator actions occur."
              />
            ) : (
              <ul className="space-y-2">
                {eventsQuery.data!.items.map((evt) => (
                  <li
                    key={evt.id}
                    className="flex items-start justify-between gap-3 rounded-md border border-border/70 bg-background/50 p-2.5 text-xs"
                  >
                    <div className="flex items-start gap-2.5">
                      <div className="mt-0.5 shrink-0">
                        <EventTypeIcon type={evt.type} />
                      </div>
                      <div>
                        <p className="text-foreground">{evt.message}</p>
                        <p className="mt-0.5 font-mono text-[10px] text-muted-foreground">
                          source: {evt.source}
                          {evt.ref_id ? ` | ref: ${evt.ref_id}` : ""}
                        </p>
                      </div>
                    </div>
                    <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                      {formatShortTime(evt.ts)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      <AcknowledgeAlarmDialog
        alarm={ackTarget}
        open={Boolean(ackTarget)}
        onClose={() => setAckTarget(null)}
      />
    </div>
  );
}

