import { useMemo, useState } from "react";
import {
  BrainCircuit,
  ChevronDown,
  ChevronRight,
  FileBarChart2,
  Info,
  Play,
  Sparkles,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApiClientError } from "@/api/client";
import type { BoschRecordingInferenceResponse, InferenceRunResponse } from "@/api/types";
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
  Input,
  Select,
} from "@/components/common/ui";
import { BoschDatasetCard } from "@/components/ml/BoschDatasetCard";
import { EvaluationMetricsPanel } from "@/components/ml/ConfusionMatrixHeatmap";
import { ENV } from "@/config/env";
import { useBoschRecordingInference } from "@/hooks/useBoschRecordingInference";
import { useDatasets } from "@/hooks/useDatasets";
import { useInference } from "@/hooks/useInference";
import { useMetrics } from "@/hooks/useMetrics";
import { useModelStatus } from "@/hooks/useModelStatus";
import { formatUtcTimestamp } from "@/lib/utils";

const EXPECTED_SCHEMA_EXAMPLE = {
  model_status: {
    status: "unavailable | ready",
    source: "model | none",
    model_id: null,
    version: null,
    task: null,
    dataset_name: null,
    classes: [],
    input_spec: null,
    trained_at: null,
  },
  inference_run: {
    status: "ok",
    source: "model",
    model_id: null,
    model_version: null,
    inference_time_ms: null,
    prediction: {
      label: null,
      classes: [],
      probabilities: {},
    },
    signals_preview: {
      channels: [],
      sampling_rate_hz: null,
      samples: [],
    },
  },
  metrics: {
    available: false,
    reason: null,
  },
};

export function AnalyticsPage() {
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [windowStartIndex, setWindowStartIndex] = useState(0);
  const [inferenceResult, setInferenceResult] =
    useState<InferenceRunResponse | null>(null);
  const [modelUnavailableMsg, setModelUnavailableMsg] = useState<string | null>(
    null
  );
  const [schemaOpen, setSchemaOpen] = useState(false);
  const [recordingPath, setRecordingPath] = useState("");
  const [recordingResult, setRecordingResult] =
    useState<BoschRecordingInferenceResponse | null>(null);

  const modelStatusQuery = useModelStatus();
  const datasetsQuery = useDatasets();
  const metricsQuery = useMetrics();
  const inferenceMutation = useInference();
  const recordingMutation = useBoschRecordingInference();

  const modelReady = !ENV.USE_MOCK && modelStatusQuery.data?.status === "ready";
  const datasets = datasetsQuery.data?.items ?? [];

  const handleRunInference = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDatasetId || !modelReady) return;
    setModelUnavailableMsg(null);
    try {
      const res = await inferenceMutation.mutateAsync({
        model_id: modelStatusQuery.data?.model_id ?? undefined,
        input: {
          dataset_id: selectedDatasetId,
          window_start_index: windowStartIndex,
        },
      });
      setInferenceResult(res);
    } catch (err) {
      if (
        err instanceof ApiClientError &&
        (err.status === 503 || err.code === "MODEL_UNAVAILABLE")
      ) {
        setInferenceResult(null);
        setModelUnavailableMsg(err.message);
      }
    }
  };

  const handleRunRecordingInference = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recordingPath.trim() || !modelReady) return;
    setRecordingResult(null);
    try {
      const res = await recordingMutation.mutateAsync({
        recording_path: recordingPath.trim(),
        threshold: 0.20,
      });
      setRecordingResult(res);
    } catch {
      // hook already toasts
    }
  };

  const previewChartData = useMemo(() => {
    if (!inferenceResult?.signals_preview?.samples) return [];
    return inferenceResult.signals_preview.samples.map((sample, index) => ({
      index,
      ...sample,
    }));
  }, [inferenceResult]);

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-2 rounded-lg border border-blue-500/30 bg-blue-500/5 p-3 text-xs text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-500" aria-hidden="true" />
        <p>
          Bosch deep-learning evaluation and vibration anomaly categories are
          separate from UCI Hydraulic results and rule-based threshold alarms.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BrainCircuit className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Model Registration Status</span>
          </CardTitle>
          <CardDescription>
            Served exclusively by GET /model/status
          </CardDescription>
        </CardHeader>
        <CardContent>
          {modelStatusQuery.isLoading ? (
            <PanelSkeleton rows={2} className="border-0 shadow-none" />
          ) : modelStatusQuery.isError ? (
            <ErrorState
              title="Failed to query model status"
              error={modelStatusQuery.error}
              onRetry={() => modelStatusQuery.refetch()}
            />
          ) : modelStatusQuery.data?.status === "unavailable" ? (
            <EmptyState
              title="No trained Bosch model is registered. Predictions are unavailable."
              description={
                modelStatusQuery.data.reason ??
                "Register a trained Bosch vibration model on the FastAPI backend to enable inference."
              }
              icon={<BrainCircuit className="h-8 w-8 text-muted-foreground" />}
            />
          ) : modelStatusQuery.data ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center gap-2">
                <StatusBadge status="normal" labelOverride="Model Ready" />
                <span className="font-mono text-muted-foreground">
                  {modelStatusQuery.data.model_id} (v
                  {modelStatusQuery.data.version ?? "--"})
                </span>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Task</dt>
                  <dd className="mt-0.5 font-semibold">
                    {modelStatusQuery.data.task ?? "--"}
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Dataset</dt>
                  <dd className="mt-0.5 font-semibold">
                    {modelStatusQuery.data.dataset_name ?? "--"}
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Classes (API)</dt>
                  <dd className="mt-0.5 font-mono">
                    {(modelStatusQuery.data.classes ?? []).join(", ") || "--"}
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Trained At</dt>
                  <dd className="mt-0.5 font-mono">
                    {formatUtcTimestamp(modelStatusQuery.data.trained_at)}
                  </dd>
                </div>
              </dl>
              {modelStatusQuery.data.input_spec && (
                <div className="rounded border border-border bg-muted/30 p-2.5 font-mono text-[11px]">
                  Input spec: {JSON.stringify(modelStatusQuery.data.input_spec)}
                </div>
              )}
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Play className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Run Vibration Anomaly Inference</span>
          </CardTitle>
          <CardDescription>
            Executes POST /inference/run on an uploaded Bosch dataset window.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={handleRunInference}
            className="grid gap-3 sm:grid-cols-3 sm:items-end"
          >
            <div>
              <label
                htmlFor="inf-dataset"
                className="mb-1 block text-xs font-medium text-foreground"
              >
                Uploaded Dataset
              </label>
              <Select
                id="inf-dataset"
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value)}
                disabled={!modelReady || datasets.length === 0}
              >
                <option value="">
                  {datasets.length === 0
                    ? "No uploaded datasets available"
                    : "Select a dataset..."}
                </option>
                {datasets.map((dataset) => (
                  <option key={dataset.dataset_id} value={dataset.dataset_id}>
                    {dataset.name} ({dataset.filename})
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label
                htmlFor="inf-window"
                className="mb-1 block text-xs font-medium text-foreground"
              >
                Window Start Index
              </label>
              <Input
                id="inf-window"
                type="number"
                min={0}
                value={windowStartIndex}
                onChange={(e) => setWindowStartIndex(Number(e.target.value) || 0)}
                disabled={!modelReady}
              />
            </div>

            <div>
              <Button
                type="submit"
                disabled={
                  !modelReady || !selectedDatasetId || inferenceMutation.isPending
                }
              >
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                {inferenceMutation.isPending ? "Running..." : "Run inference"}
              </Button>
            </div>
          </form>

          {!modelReady && (
            <p className="text-xs text-muted-foreground">
              Inference is disabled because no trained Bosch model is currently
              registered on the backend.
            </p>
          )}

          {modelUnavailableMsg && (
            <EmptyState
              title="No trained Bosch model is registered. Predictions are unavailable."
              description={modelUnavailableMsg}
            />
          )}

          {inferenceMutation.isError && !modelUnavailableMsg && (
            <ErrorState
              title="Bosch inference failed"
              error={inferenceMutation.error}
            />
          )}

          {inferenceResult && inferenceResult.source === "model" && (
            <div className="space-y-4 rounded-lg border border-border bg-muted/20 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge className="border-blue-500/40 bg-blue-500/15 text-blue-700 dark:text-blue-300">
                    Bosch model output
                  </Badge>
                  <span className="font-mono text-sm font-bold text-foreground">
                    Predicted class: {inferenceResult.prediction.label}
                  </span>
                </div>
                <span className="font-mono text-xs text-muted-foreground">
                  {inferenceResult.model_id} v{inferenceResult.model_version} |{" "}
                  {inferenceResult.inference_time_ms} ms
                </span>
              </div>

              <div className="space-y-2">
                <p className="text-xs font-semibold text-foreground">
                  Class Probabilities (API)
                </p>
                {inferenceResult.prediction.classes.map((className) => {
                  const probability =
                    inferenceResult.prediction.probabilities[className] ?? 0;
                  const percent = Math.max(0, Math.min(100, probability * 100));
                  return (
                    <div key={className} className="space-y-1">
                      <div className="flex justify-between font-mono text-xs">
                        <span>{className}</span>
                        <span>{percent.toFixed(2)}%</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded bg-muted">
                        <div
                          className="h-full bg-primary"
                          style={{ width: `${percent}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              {previewChartData.length > 0 && (
                <div
                  className="h-48 w-full"
                  role="img"
                  aria-label="Vibration window signal preview"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={previewChartData}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                        stroke="hsl(var(--border))"
                      />
                      <XAxis dataKey="index" tick={{ fontSize: 10 }} />
                      <YAxis tick={{ fontSize: 10 }} />
                      <Tooltip />
                      {inferenceResult.signals_preview.channels.map(
                        (channel, index) => (
                          <Line
                            key={channel}
                            type="monotone"
                            dataKey={channel}
                            stroke={["#06b6d4", "#10b981", "#f59e0b"][index % 3]}
                            dot={false}
                            isAnimationActive={false}
                          />
                        )
                      )}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Bosch Evaluation Metrics</CardTitle>
          <CardDescription>
            Metrics served by GET /metrics. Values come from the backend
            evaluation artifact and are never computed client-side.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {metricsQuery.isLoading ? (
            <PanelSkeleton rows={3} className="border-0 shadow-none" />
          ) : metricsQuery.isError ? (
            <ErrorState
              title="Failed to load Bosch evaluation metrics"
              error={metricsQuery.error}
              onRetry={() => metricsQuery.refetch()}
            />
          ) : !metricsQuery.data || !metricsQuery.data.available ? (
            <EmptyState
              title="Bosch training/evaluation results are not available."
              description={
                metricsQuery.data?.reason ??
                "No completed Bosch training run has published real held-out evaluation metrics."
              }
            />
          ) : (
            <EvaluationMetricsPanel data={metricsQuery.data} />
          )}
        </CardContent>
      </Card>

      {ENV.USE_MOCK && (
        <Card>
          <button
            type="button"
            onClick={() => setSchemaOpen((value) => !value)}
            aria-expanded={schemaOpen}
            className="flex w-full items-center justify-between p-4 text-left text-xs font-semibold text-foreground hover:bg-muted/30"
          >
            <span>Expected response format (mock mode schema reference)</span>
            {schemaOpen ? (
              <ChevronDown className="h-4 w-4" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
          {schemaOpen && (
            <CardContent>
              <pre className="overflow-x-auto rounded-md border border-border bg-muted/40 p-3 font-mono text-[11px] text-muted-foreground">
                {JSON.stringify(EXPECTED_SCHEMA_EXAMPLE, null, 2)}
              </pre>
            </CardContent>
          )}
        </Card>
      )}

      <BoschDatasetCard showClassNote />

      {/* Recording-level inference card */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileBarChart2 className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Bosch Recording-Level Inference</span>
          </CardTitle>
          <CardDescription>
            Slides all 2048-sample windows over a full HDF5 recording and returns
            the mean bad-probability. Uses POST /bosch/recording/infer. The path
            must be relative to the server-side BOSCH_DATA_DIR.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={handleRunRecordingInference}
            className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end"
          >
            <div>
              <label
                htmlFor="rec-path"
                className="mb-1 block text-xs font-medium text-foreground"
              >
                Recording path (relative to BOSCH_DATA_DIR)
              </label>
              <Input
                id="rec-path"
                type="text"
                placeholder="e.g. M01/OP00/good/rec_001.h5"
                value={recordingPath}
                onChange={(e) => setRecordingPath(e.target.value)}
                disabled={!modelReady}
                className="font-mono text-xs"
              />
              <p className="mt-1 text-[11px] text-muted-foreground">
                Relative path only. Absolute paths and directory traversal are
                rejected by the server.
              </p>
            </div>
            <div>
              <Button
                type="submit"
                disabled={
                  !modelReady ||
                  !recordingPath.trim() ||
                  recordingMutation.isPending
                }
              >
                <Play className="h-4 w-4" aria-hidden="true" />
                {recordingMutation.isPending ? "Running..." : "Run on recording"}
              </Button>
            </div>
          </form>

          {!modelReady && (
            <p className="text-xs text-muted-foreground">
              Inference is disabled until the backend reports a valid trained
              Bosch model.
            </p>
          )}

          {recordingMutation.isError && (
            <ErrorState
              title="Recording inference failed"
              error={recordingMutation.error}
              onRetry={() =>
                recordingMutation.mutate({
                  recording_path: recordingPath.trim(),
                  threshold: 0.20,
                })
              }
            />
          )}

          {recordingResult && recordingResult.source === "model" && (
            <div className="space-y-3 rounded-lg border border-border bg-muted/20 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge className="border-blue-500/40 bg-blue-500/15 text-blue-700 dark:text-blue-300">
                    Bosch recording result
                  </Badge>
                  <span className="font-mono text-sm font-bold text-foreground">
                    {recordingResult.prediction.label === "bad"
                      ? "⚠ Anomalous vibration"
                      : "✓ Normal vibration"}
                  </span>
                </div>
                <span className="font-mono text-xs text-muted-foreground">
                  {recordingResult.model_id} v{recordingResult.model_version} ·{" "}
                  {recordingResult.inference_time_ms} ms
                </span>
              </div>

              <dl className="grid gap-3 text-xs sm:grid-cols-3">
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Mean bad probability</dt>
                  <dd className="mt-0.5 font-mono font-bold text-lg">
                    {(recordingResult.prediction.bad_probability * 100).toFixed(2)}%
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Threshold applied</dt>
                  <dd className="mt-0.5 font-mono">
                    {(recordingResult.prediction.threshold * 100).toFixed(0)}%
                  </dd>
                  <dd className="text-muted-foreground text-[11px]">
                    validation-selected
                  </dd>
                </div>
                <div className="rounded border border-border p-2.5">
                  <dt className="text-muted-foreground">Windows / samples</dt>
                  <dd className="mt-0.5 font-mono">
                    {recordingResult.recording.window_count} ×{" "}
                    {recordingResult.recording.n_samples.toLocaleString()} pts
                  </dd>
                </div>
              </dl>

              {(recordingResult.recording.machine ||
                recordingResult.recording.operation) && (
                <div className="text-xs text-muted-foreground">
                  {[
                    recordingResult.recording.machine,
                    recordingResult.recording.operation,
                    recordingResult.recording.label_hint
                      ? `dir: ${recordingResult.recording.label_hint}`
                      : null,
                  ]
                    .filter(Boolean)
                    .join(" / ")}
                </div>
              )}

              <p className="text-[11px] text-muted-foreground">
                Mean bad-probability is aggregated across all windows.
                Classification is not equivalent to real-time PLC fault detection.
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}