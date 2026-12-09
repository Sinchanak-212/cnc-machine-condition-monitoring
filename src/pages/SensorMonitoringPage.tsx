import { useMemo, useState } from "react";
import { Filter, Search } from "lucide-react";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import { Input, Select } from "@/components/common/ui";
import { SensorDetailPanel } from "@/components/sensors/SensorDetailPanel";
import { SUBSYSTEM_LABELS, SUBSYSTEM_ORDER } from "@/config/constants";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import { useSensors } from "@/hooks/useSensors";
import { useSensorsCurrent } from "@/hooks/useSensorsCurrent";

export function SensorMonitoringPage() {
  const [subsystemFilter, setSubsystemFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);

  const sensorsMetaQuery = useSensors();
  const sensorsCurrentQuery = useSensorsCurrent();

  const metaById = useMemo(() => {
    const map = new Map<string, NonNullable<typeof sensorsMetaQuery.data>["items"][number]>();
    for (const item of sensorsMetaQuery.data?.items ?? []) {
      map.set(item.sensor_id, item);
    }
    return map;
  }, [sensorsMetaQuery.data?.items]);

  const grouped = useMemo(() => {
    const items = sensorsCurrentQuery.data?.items ?? [];
    const term = debouncedSearch.trim().toLowerCase();

    const filtered = items.filter((item) => {
      if (subsystemFilter !== "all" && item.subsystem !== subsystemFilter) {
        return false;
      }
      if (
        term &&
        !item.name.toLowerCase().includes(term) &&
        !item.sensor_id.toLowerCase().includes(term)
      ) {
        return false;
      }
      return true;
    });

    const groups = new Map<string, typeof filtered>();
    for (const subsystem of SUBSYSTEM_ORDER) {
      groups.set(subsystem, []);
    }
    for (const item of filtered) {
      const existing = groups.get(item.subsystem) ?? [];
      existing.push(item);
      groups.set(item.subsystem, existing);
    }

    return Array.from(groups.entries()).filter(([, list]) => list.length > 0);
  }, [sensorsCurrentQuery.data?.items, subsystemFilter, debouncedSearch]);

  if (sensorsCurrentQuery.isLoading) {
    return (
      <div className="grid gap-4 lg:grid-cols-2">
        <PanelSkeleton rows={4} />
        <PanelSkeleton rows={4} />
      </div>
    );
  }

  if (sensorsCurrentQuery.isError) {
    return (
      <ErrorState
        title="Failed to load sensor telemetry"
        error={sensorsCurrentQuery.error}
        onRetry={() => sensorsCurrentQuery.refetch()}
      />
    );
  }

  const source = sensorsCurrentQuery.data?.source ?? "none";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-card p-3">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] max-w-sm flex-1">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Filter sensors by name or ID"
              placeholder="Filter sensors by name or ID..."
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              className="pl-8"
            />
          </div>

          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
            <Select
              aria-label="Filter by subsystem"
              value={subsystemFilter}
              onChange={(event) => setSubsystemFilter(event.target.value)}
              className="w-48"
            >
              <option value="all">All Subsystems</option>
              {SUBSYSTEM_ORDER.map((subsystem) => (
                <option key={subsystem} value={subsystem}>
                  {SUBSYSTEM_LABELS[subsystem] ?? subsystem}
                </option>
              ))}
            </Select>
          </div>
        </div>

        <p className="font-mono text-xs text-muted-foreground">
          {sensorsCurrentQuery.data?.items.length ?? 0} sensors active
        </p>
      </div>

      {grouped.length === 0 ? (
        <EmptyState
          title="No matching sensors"
          description="Try clearing the search query or changing the subsystem filter."
        />
      ) : (
        grouped.map(([subsystemKey, items]) => (
          <section
            key={subsystemKey}
            aria-label={SUBSYSTEM_LABELS[subsystemKey] ?? subsystemKey}
            className="space-y-3"
          >
            <h2 className="border-b border-border pb-1.5 text-sm font-semibold uppercase tracking-wider text-primary">
              {SUBSYSTEM_LABELS[subsystemKey] ?? subsystemKey}
            </h2>
            <div className="grid gap-4 xl:grid-cols-2">
              {items.map((sensor) => (
                <SensorDetailPanel
                  key={sensor.sensor_id}
                  sensor={sensor}
                  meta={metaById.get(sensor.sensor_id)}
                  globalSource={source}
                />
              ))}
            </div>
          </section>
        ))
      )}
    </div>
  );
}
