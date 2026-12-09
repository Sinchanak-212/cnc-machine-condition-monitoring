import { useEffect, useState } from "react";
import { BrainCircuit, Play, Upload } from "lucide-react";
import { normalizeApiError } from "@/api";
import type { DatasetItem } from "@/api/types";
import { DataSourceBadge } from "@/components/common/DataSourceBadge";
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
import { DATASET_UPLOAD_CONFIG } from "@/config/constants";
import { ENV } from "@/config/env";
import { useDatasets, useUploadDataset } from "@/hooks/useDatasets";
import { useInference } from "@/hooks/useInference";
import { useModelStatus } from "@/hooks/useModelStatus";

function predictionLabel(label: string): string {
  if (label === "good") return "Normal vibration";
  if (label === "bad") return "Anomalous vibration";
  return label;
}

function getConfidence(probabilities: Record<string, number>): number | null {
  const scores = Object.values(probabilities).filter(
    (score) => Number.isFinite(score) && score >= 0 && score <= 1
  );
  return scores.length > 0 ? Math.max(...scores) : null;
}

export function FailurePredictionPage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [fileError, setFileError] = useState<string | null>(null);
  const modelQuery = useModelStatus();
  const datasetsQuery = useDatasets();
  const uploadMutation = useUploadDataset();
  const inferenceMutation = useInference();
  const datasets = datasetsQuery.data?.items ?? [];
  const selectedDataset = datasets.find(
    (dataset) => dataset.dataset_id === selectedDatasetId
  );
  const modelReady = !ENV.USE_MOCK && modelQuery.data?.status === "ready";

  useEffect(() => {
    if (!selectedDatasetId && datasets.length > 0) {
      setSelectedDatasetId(datasets[0].dataset_id);
    }
  }, [datasets, selectedDatasetId]);

  const handleFileChange = (file: File | null) => {
    setFileError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const supported = DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.some((ext) =>
      file.name.toLowerCase().endsWith(ext)
    );
    if (!supported) {
      setFileError("Choose an HDF5 (.h5) or CSV vibration recording.");
      setSelectedFile(null);
      return;
    }
    if (file.size > DATASET_UPLOAD_CONFIG.MAX_SIZE_BYTES) {
      setFileError(
        `File exceeds the ${DATASET_UPLOAD_CONFIG.MAX_SIZE_LABEL} upload limit.`
      );
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const uploadDataset = async () => {
    if (!selectedFile || ENV.USE_MOCK) return;
    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("name", selectedFile.name);
    try {
      const response = await uploadMutation.mutateAsync({ formData });
      setSelectedDatasetId(response.dataset.dataset_id);
      setSelectedFile(null);
    } catch {
      // The upload hook reports the API error in a toast.
    }
  };

  const runPrediction = () => {
    if (!selectedDatasetId || !modelReady) return;
    inferenceMutation.mutate({
      input: { dataset_id: selectedDatasetId, window_start_index: 0 },
    });
  };

  const prediction = inferenceMutation.data?.prediction;
  const confidence = prediction ? getConfidence(prediction.probabilities) : null;

  return (
    <div className="space-y-6">
      <header>
        <p className="text-xs font-medium uppercase tracking-wider text-primary">
          Bosch vibration model
        </p>
        <h2 className="text-base font-semibold text-foreground sm:text-lg">
          Failure Prediction
        </h2>
        <p className="mt-1 max-w-3xl text-xs text-muted-foreground">
          Classifies a window from an uploaded Bosch-format recording as good
          or anomalous vibration. This offline dataset inference is not a
          prediction from the live CNC sensor stream.
        </p>
      </header>

      {ENV.USE_MOCK && (
        <div
          role="status"
          className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-muted-foreground"
        >
          Frontend mock mode is active. Bosch model status and predictions are
          unavailable until VITE_USE_MOCK=false connects to FastAPI.
        </div>
      )}

      {modelQuery.isLoading ? (
        <PanelSkeleton rows={2} />
      ) : modelQuery.isError ? (
        <ErrorState
          title="Bosch model status unavailable"
          error={modelQuery.error}
          onRetry={() => modelQuery.refetch()}
        />
      ) : modelReady ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-primary" aria-hidden="true" />
              Bosch model ready
            </CardTitle>
            <CardDescription>
              {modelQuery.data?.task ?? "Good vs anomalous vibration classification"}
              {modelQuery.data?.version ? ` · version ${modelQuery.data.version}` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {datasetsQuery.isLoading ? (
              <PanelSkeleton rows={2} />
            ) : datasetsQuery.isError ? (
              <ErrorState
                title="Uploaded recordings unavailable"
                error={datasetsQuery.error}
                onRetry={() => datasetsQuery.refetch()}
              />
            ) : (
              <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Bosch recording</span>
                  <select
                    value={selectedDatasetId}
                    onChange={(event) => setSelectedDatasetId(event.target.value)}
                    disabled={datasets.length === 0}
                    className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm disabled:opacity-60"
                  >
                    {datasets.length === 0 ? (
                      <option value="">No uploaded recordings</option>
                    ) : (
                      datasets.map((dataset: DatasetItem) => (
                        <option key={dataset.dataset_id} value={dataset.dataset_id}>
                          {dataset.name}
                        </option>
                      ))
                    )}
                  </select>
                </label>
                <div className="flex items-end">
                  <Button
                    onClick={runPrediction}
                    disabled={
                      !selectedDatasetId ||
                      inferenceMutation.isPending ||
                      datasetsQuery.isLoading
                    }
                  >
                    <Play className="h-4 w-4" aria-hidden="true" />
                    {inferenceMutation.isPending
                      ? "Predicting"
                      : "Predict first window"}
                  </Button>
                </div>
              </div>
            )}

            {selectedDataset && (
              <div className="flex flex-wrap items-center gap-2">
                <DataSourceBadge source={selectedDataset.source} />
                <span className="text-xs text-muted-foreground">
                  Offline uploaded recording · inference window starts at sample 0
                </span>
              </div>
            )}

            <div className="rounded-md border border-border bg-muted/30 p-3">
              <p className="text-sm font-medium">Add a recording</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Use the Bosch HDF5 dataset (`vibration_data`, X/Y/Z, 2 kHz) or a
                CSV with X/Y/Z columns. Files are limited to 100 MB per upload.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <input
                  type="file"
                  accept=".h5,.csv"
                  disabled={ENV.USE_MOCK || uploadMutation.isPending}
                  onChange={(event) =>
                    handleFileChange(event.target.files?.[0] ?? null)
                  }
                  className="max-w-full text-xs text-muted-foreground file:mr-3 file:rounded-md file:border file:border-border file:bg-secondary file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-foreground disabled:opacity-50"
                />
                <Button
                  variant="secondary"
                  onClick={uploadDataset}
                  disabled={
                    ENV.USE_MOCK || !selectedFile || uploadMutation.isPending
                  }
                >
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  {uploadMutation.isPending ? "Uploading" : "Upload recording"}
                </Button>
              </div>
              {selectedFile && (
                <p className="mt-2 text-xs text-muted-foreground">
                  Selected: {selectedFile.name}
                </p>
              )}
              {fileError && (
                <p role="alert" className="mt-2 text-xs text-red-600">
                  {fileError}
                </p>
              )}
              {uploadMutation.isError && (
                <p role="alert" className="mt-2 text-xs text-red-600">
                  {normalizeApiError(uploadMutation.error, false).message}
                </p>
              )}
            </div>
          </CardContent>
        </Card>
      ) : (
        <EmptyState
          title="Bosch prediction model unavailable"
          description={
            modelQuery.data?.reason ??
            "The backend has no valid Bosch vibration model artifact registered."
          }
          icon={<BrainCircuit className="h-8 w-8" aria-hidden="true" />}
        />
      )}

      {inferenceMutation.isError && (
        <ErrorState
          title="Bosch inference failed"
          error={inferenceMutation.error}
          onRetry={runPrediction}
        />
      )}

      {prediction && (
        <Card aria-label="Prediction result">
          <CardHeader>
            <CardTitle>Prediction result</CardTitle>
            <CardDescription>
              Based on {selectedDataset?.name ?? "the selected uploaded recording"}.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm text-muted-foreground">Predicted condition</p>
              <p className="mt-1 text-2xl font-semibold">
                {predictionLabel(prediction.label)}
              </p>
            </div>
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">
                Maximum model score
              </p>
              <p className="font-mono text-xl font-semibold">
                {confidence === null ? "Unavailable" : `${(confidence * 100).toFixed(1)}%`}
              </p>
            </div>
            <Badge className="border-blue-500/40 bg-blue-500/10 text-blue-700 dark:text-blue-300">
              Bosch model output
            </Badge>
            <p className="basis-full text-xs text-muted-foreground">
              The score is a softmax output and is not calibrated as a real-world
              fault probability. Dataset labels and this single-window result do
              not establish machine-specific predictive maintenance capability.
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
