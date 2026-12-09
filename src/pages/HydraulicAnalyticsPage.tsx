import { BrainCircuit, Play, RefreshCw } from "lucide-react";
import { EmptyState, ErrorState, PanelSkeleton } from "@/components/common/States";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/common/ui";
import { ENV } from "@/config/env";
import {
  useHydraulicInference,
  useHydraulicMetrics,
  useHydraulicModelStatus,
} from "@/hooks/useHydraulicAnalytics";
import { formatUtcTimestamp } from "@/lib/utils";

const HYDRAULIC_TARGETS = [
  { key: "cooler_condition", label: "Cooler condition" },
  { key: "valve_condition", label: "Valve condition" },
  { key: "internal_pump_leakage", label: "Internal pump leakage" },
  { key: "accumulator_pressure", label: "Accumulator pressure" },
] as const;

function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}

function displayNumber(value: unknown): string {
  return typeof value === "number" && Number.isFinite(value)
    ? value.toLocaleString()
    : "--";
}

function percent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

export function HydraulicAnalyticsPage() {
  const statusQuery = useHydraulicModelStatus();
  const metricsQuery = useHydraulicMetrics();
  const inferenceMutation = useHydraulicInference();
  const model = statusQuery.data;
  const metrics = metricsQuery.data;
  const training = asRecord(model?.training);
  const split = asRecord(training?.split);
  const data = asRecord(model?.data);
  const inputSpec = asRecord(model?.input_spec);
  const ready = model?.status === "ready";
  const inference = inferenceMutation.data;

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-blue-500/30 bg-blue-500/5 p-3 text-xs text-muted-foreground">
        This panel uses the UCI hydraulic-system dataset and its four component
        targets. It is separate from the Bosch CNC vibration model and from
        rule-based machine alarms. The stability flag is not a prediction target.
        {ENV.USE_MOCK && (
          <p className="mt-1 font-medium text-amber-700 dark:text-amber-300">
            Frontend mock mode is active; model predictions are intentionally
            unavailable. Set VITE_USE_MOCK=false to connect to FastAPI.
          </p>
        )}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BrainCircuit className="h-4 w-4 text-primary" aria-hidden="true" />
            Hydraulic model registration
          </CardTitle>
          <CardDescription>
            Live artifact status from GET /hydraulic/model/status
          </CardDescription>
        </CardHeader>
        <CardContent>
          {statusQuery.isLoading ? (
            <PanelSkeleton rows={2} className="border-0 shadow-none" />
          ) : statusQuery.isError ? (
            <ErrorState
              title="Could not load hydraulic model status"
              error={statusQuery.error}
              onRetry={() => statusQuery.refetch()}
            />
          ) : !ready ? (
            <EmptyState
              title="Trained UCI hydraulic model unavailable"
              description={
                model?.reason ??
                "The backend has not registered a trained hydraulic checkpoint and metadata."
              }
              icon={<BrainCircuit className="h-8 w-8 text-muted-foreground" />}
            />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                  Real model ready
                </Badge>
                <span className="font-mono text-muted-foreground">
                  {model.model_id} · v{model.version}
                </span>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Dataset</dt>
                  <dd className="mt-0.5 font-semibold">{model.dataset_name}</dd>
                  <dd className="text-muted-foreground">{model.dataset_source}</dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Training set</dt>
                  <dd className="mt-0.5 font-mono">
                    {displayNumber(split?.n_train)} cycles ·{" "}
                    {displayNumber(inputSpec?.feature_count)} features
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Validation / test</dt>
                  <dd className="mt-0.5 font-mono">
                    {displayNumber(split?.n_val)} / {displayNumber(split?.n_test)} cycles
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Training</dt>
                  <dd className="mt-0.5 font-mono">
                    Seed {displayNumber(training?.seed)} · epoch{" "}
                    {displayNumber(training?.best_epoch)}
                  </dd>
                  <dd className="text-muted-foreground">
                    {formatUtcTimestamp(model.trained_at)}
                  </dd>
                </div>
              </dl>
              <p className="text-muted-foreground">
                {displayNumber(data?.cycle_count)} source cycles · train-only
                feature scaling · temporal block split with boundary purge
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Four-component condition inference</CardTitle>
          <CardDescription>
            Predicts one held-out UCI test cycle using POST /hydraulic/inference.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Button
            onClick={() => inferenceMutation.mutate({})}
            disabled={!ready || inferenceMutation.isPending}
          >
            {inferenceMutation.isPending ? (
              <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Play className="h-4 w-4" aria-hidden="true" />
            )}
            {inferenceMutation.isPending
              ? "Running model..."
              : "Predict held-out test cycle"}
          </Button>

          {!ready && (
            <p className="text-xs text-muted-foreground">
              Inference is disabled until the backend reports a valid trained
              checkpoint and preprocessing metadata.
            </p>
          )}
          {inferenceMutation.isError && (
            <ErrorState
              title="Hydraulic inference failed"
              error={inferenceMutation.error}
              onRetry={() => inferenceMutation.mutate({})}
            />
          )}
          {inference && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge className="border-blue-500/40 bg-blue-500/10 text-blue-700 dark:text-blue-300">
                  Backend model output
                </Badge>
                <span className="font-mono text-muted-foreground">
                  Held-out cycle {inference.cycle_index ?? "--"} ·{" "}
                  {inference.model_id} v{inference.model_version} ·{" "}
                  {inference.inference_time_ms} ms
                </span>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {HYDRAULIC_TARGETS.map(({ key, label }) => {
                  const prediction = inference.predictions[key];
                  if (!prediction) return null;
                  return (
                    <Card key={key}>
                      <CardHeader className="pb-2">
                        <CardTitle>{label}</CardTitle>
                        <CardDescription>
                          {prediction.label} · original value {prediction.value}
                        </CardDescription>
                      </CardHeader>
                      <CardContent className="space-y-2">
                        <div className="flex justify-between text-xs">
                          <span className="text-muted-foreground">Confidence</span>
                          <span className="font-mono font-semibold">
                            {percent(prediction.confidence)}
                          </span>
                        </div>
                        {prediction.probabilities.map((item) => (
                          <div key={item.value} className="space-y-1">
                            <div className="flex justify-between gap-2 text-[11px]">
                              <span className="text-muted-foreground">{item.label}</span>
                              <span className="font-mono">
                                {percent(item.probability)}
                              </span>
                            </div>
                            <div className="h-1.5 overflow-hidden rounded bg-muted">
                              <div
                                className="h-full bg-primary"
                                style={{
                                  width: `${Math.min(100, item.probability * 100)}%`,
                                }}
                              />
                            </div>
                          </div>
                        ))}
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Held-out test evaluation</CardTitle>
          <CardDescription>
            Per-component metrics and confusion matrices are loaded from
            GET /hydraulic/metrics; test data was not used for model selection.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {metricsQuery.isLoading ? (
            <PanelSkeleton rows={3} className="border-0 shadow-none" />
          ) : metricsQuery.isError ? (
            <ErrorState
              title="Could not load hydraulic evaluation metrics"
              error={metricsQuery.error}
              onRetry={() => metricsQuery.refetch()}
            />
          ) : !metrics || !metrics.available ? (
            <EmptyState
              title="Hydraulic evaluation metrics unavailable"
              description={metrics?.reason ?? undefined}
            />
          ) : (
            <div className="space-y-4">
              <div className="text-xs text-muted-foreground">
                {metrics.evaluated_on} · {metrics.model_id} v{metrics.version}
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {[
                  ["Exact-match accuracy", metrics.overall.exact_match_accuracy],
                  ["Mean target accuracy", metrics.overall.mean_target_accuracy],
                  ["Mean macro F1", metrics.overall.mean_target_f1_macro],
                ].map(([label, value]) => (
                  <Card key={label}>
                    <CardContent className="p-4">
                      <p className="text-xs text-muted-foreground">{label}</p>
                      <p className="mt-1 font-mono text-2xl font-bold">
                        {typeof value === "number" ? percent(value) : "--"}
                      </p>
                    </CardContent>
                  </Card>
                ))}
              </div>
              {HYDRAULIC_TARGETS.map(({ key, label }) => {
                const target = metrics.targets[key];
                if (!target) return null;
                return (
                  <Card key={key}>
                    <CardHeader>
                      <CardTitle>{label}</CardTitle>
                      <CardDescription>
                        Accuracy {percent(target.metrics.accuracy)} · Precision{" "}
                        {percent(target.metrics.precision_macro)} · Recall{" "}
                        {percent(target.metrics.recall_macro)} · Macro F1{" "}
                        {percent(target.metrics.f1_macro)}
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div className="overflow-x-auto">
                        <table className="w-full border-collapse text-[11px]">
                          <thead>
                            <tr>
                              <th className="border border-border bg-muted/40 p-2 text-left">
                                Actual \ Predicted
                              </th>
                              {target.confusion_matrix.labels.map((classLabel) => (
                                <th
                                  key={classLabel}
                                  className="border border-border bg-muted/40 p-2"
                                >
                                  {classLabel}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {target.confusion_matrix.matrix.map((row, rowIndex) => (
                              <tr key={target.confusion_matrix.labels[rowIndex]}>
                                <th className="border border-border bg-muted/40 p-2 text-left">
                                  {target.confusion_matrix.labels[rowIndex]}
                                </th>
                                {row.map((count, columnIndex) => (
                                  <td
                                    key={target.confusion_matrix.numeric_labels[columnIndex]}
                                    className="border border-border p-2 text-center font-mono"
                                  >
                                    {count}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full border-collapse text-xs">
                          <thead>
                            <tr className="border-b border-border text-left text-muted-foreground">
                              <th className="py-2 pr-3">Class</th>
                              <th className="py-2 pr-3">Precision</th>
                              <th className="py-2 pr-3">Recall</th>
                              <th className="py-2 pr-3">F1</th>
                              <th className="py-2">Support</th>
                            </tr>
                          </thead>
                          <tbody>
                            {target.per_class.map((item) => (
                              <tr key={item.value} className="border-b border-border/60">
                                <td className="py-2 pr-3">
                                  {item.label} ({item.value})
                                </td>
                                <td className="py-2 pr-3 font-mono">
                                  {percent(item.precision)}
                                </td>
                                <td className="py-2 pr-3 font-mono">
                                  {percent(item.recall)}
                                </td>
                                <td className="py-2 pr-3 font-mono">
                                  {percent(item.f1)}
                                </td>
                                <td className="py-2 font-mono">{item.support}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      {target.weak_classes.length > 0 && (
                        <p className="text-xs text-amber-700 dark:text-amber-300">
                          Weak classes (F1 below 0.50):{" "}
                          {target.weak_classes.map((item) => item.label).join(", ")}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
