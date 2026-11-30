import { useRef, useState } from "react";
import { CheckCircle2, Database, Info, Upload } from "lucide-react";
import type { DatasetUploadResponse } from "@/api/types";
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
  Textarea,
} from "@/components/common/ui";
import { BoschDatasetCard } from "@/components/ml/BoschDatasetCard";
import { DATASET_UPLOAD_CONFIG } from "@/config/constants";
import { ENV } from "@/config/env";
import { useDatasets, useUploadDataset } from "@/hooks/useDatasets";
import { formatUtcTimestamp } from "@/lib/utils";

export function DatasetsPage() {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [datasetName, setDatasetName] = useState("");
  const [description, setDescription] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [lastUploadResult, setLastUploadResult] =
    useState<DatasetUploadResponse | null>(null);

  const datasetsQuery = useDatasets();
  const uploadMutation = useUploadDataset();

  const validateAndSetFile = (file: File | null) => {
    setClientError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    const validExt = DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.some((ext) =>
      lower.endsWith(ext)
    );
    if (!validExt) {
      setClientError(
        `Unsupported file type. Accepted extensions: ${DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.join(
          ", "
        )}`
      );
      setSelectedFile(null);
      return;
    }
    if (file.size > DATASET_UPLOAD_CONFIG.MAX_SIZE_BYTES) {
      setClientError(
        `File exceeds maximum allowed size of ${DATASET_UPLOAD_CONFIG.MAX_SIZE_LABEL}.`
      );
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
    if (!datasetName) {
      setDatasetName(file.name.replace(/\.(h5|csv)$/i, ""));
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (ENV.USE_MOCK || !selectedFile) return;

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("name", datasetName.trim() || selectedFile.name);
    if (description.trim()) {
      formData.append("description", description.trim());
    }

    setProgress(0);
    try {
      const res = await uploadMutation.mutateAsync({
        formData,
        onProgress: setProgress,
      });
      setLastUploadResult(res);
      setSelectedFile(null);
      setDatasetName("");
      setDescription("");
      if (fileInputRef.current) fileInputRef.current.value = "";
    } catch {
      // handled by mutation error toast
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start gap-2 rounded-lg border border-blue-500/30 bg-blue-500/5 p-3 text-xs text-muted-foreground">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-blue-500" aria-hidden="true" />
        <p>
          Uploading stores and validates dataset files for offline Deep Learning
          Analytics only; uploaded files do not appear as live machine data.
        </p>
      </div>

      {/* Reference Bosch Dataset Card */}
      <BoschDatasetCard showRawDataNote />

      {/* Upload Dropzone */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Upload className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Upload Vibration Dataset</span>
          </CardTitle>
          <CardDescription>
            Accepted formats:{" "}
            {DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.join(", ")} (max{" "}
            {DATASET_UPLOAD_CONFIG.MAX_SIZE_LABEL})
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {ENV.USE_MOCK && (
            <div className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-xs font-medium text-amber-800 dark:text-amber-200">
              Requires live backend: dataset upload is disabled in frontend mock
              mode.
            </div>
          )}

          <form onSubmit={handleUpload} className="space-y-4">
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                if (ENV.USE_MOCK) return;
                validateAndSetFile(e.dataTransfer.files?.[0] ?? null);
              }}
              className="flex flex-col items-center justify-center rounded-lg border-2 border-dashed border-border bg-muted/20 p-6 text-center"
            >
              <Upload
                className="mb-2 h-7 w-7 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-xs font-medium text-foreground">
                Drag and drop an{" "}
                {DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.join(" or ")} file
                here, or browse
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept={DATASET_UPLOAD_CONFIG.ACCEPTED_EXTENSIONS.join(",")}
                disabled={ENV.USE_MOCK}
                onChange={(e) =>
                  validateAndSetFile(e.target.files?.[0] ?? null)
                }
                className="mt-3 text-xs text-muted-foreground file:mr-3 file:rounded-md file:border file:border-border file:bg-secondary file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-foreground disabled:opacity-50"
              />
              {selectedFile && (
                <p className="mt-2 font-mono text-xs text-primary">
                  Selected: {selectedFile.name} (
                  {(selectedFile.size / 1024).toFixed(1)} KB)
                </p>
              )}
            </div>

            {clientError && (
              <p role="alert" className="text-xs font-medium text-red-500">
                {clientError}
              </p>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="ds-name"
                  className="mb-1 block text-xs font-medium text-foreground"
                >
                  Dataset Name
                </label>
                <Input
                  id="ds-name"
                  value={datasetName}
                  onChange={(e) => setDatasetName(e.target.value)}
                  placeholder="e.g. M01_OP01_vibration_sample"
                  disabled={ENV.USE_MOCK}
                />
              </div>
              <div>
                <label
                  htmlFor="ds-desc"
                  className="mb-1 block text-xs font-medium text-foreground"
                >
                  Description (optional)
                </label>
                <Textarea
                  id="ds-desc"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Notes on machine / process..."
                  className="min-h-[38px]"
                  disabled={ENV.USE_MOCK}
                />
              </div>
            </div>

            {uploadMutation.isPending && (
              <div className="space-y-1">
                <div className="flex justify-between font-mono text-xs">
                  <span>Uploading...</span>
                  <span>{progress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded bg-muted">
                  <div
                    className="h-full bg-primary transition-all"
                    style={{ width: `${progress}%` }}
                  />
                </div>
              </div>
            )}

            <Button
              type="submit"
              disabled={
                ENV.USE_MOCK || !selectedFile || uploadMutation.isPending
              }
            >
              {ENV.USE_MOCK
                ? "Requires live backend"
                : uploadMutation.isPending
                ? "Uploading..."
                : "Upload & Validate"}
            </Button>
          </form>

          {lastUploadResult && (
            <div className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-xs">
              <div className="flex items-center gap-2 font-semibold text-emerald-700 dark:text-emerald-300">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>Backend Validation Result</span>
              </div>
              <dl className="mt-2 grid gap-2 font-mono sm:grid-cols-3">
                <div>
                  <dt className="text-muted-foreground">Columns</dt>
                  <dd>
                    {lastUploadResult.validation.columns?.join(", ") || "--"}
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Est. Sampling Rate</dt>
                  <dd>
                    {lastUploadResult.validation.estimated_sampling_rate_hz ??
                      "--"}{" "}
                    Hz
                  </dd>
                </div>
                <div>
                  <dt className="text-muted-foreground">Rows</dt>
                  <dd>{lastUploadResult.validation.row_count ?? "--"}</dd>
                </div>
              </dl>
              {(lastUploadResult.validation.warnings ?? []).length > 0 && (
                <ul className="mt-2 list-disc pl-4 text-amber-700 dark:text-amber-300">
                  {lastUploadResult.validation.warnings!.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Uploaded Datasets List */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Database className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Uploaded Datasets</span>
          </CardTitle>
          <CardDescription>
            Datasets stored by the backend via GET /datasets
          </CardDescription>
        </CardHeader>
        <CardContent>
          {datasetsQuery.isLoading ? (
            <PanelSkeleton rows={3} className="border-0 shadow-none" />
          ) : datasetsQuery.isError ? (
            <ErrorState
              title="Failed to load uploaded datasets"
              error={datasetsQuery.error}
              onRetry={() => datasetsQuery.refetch()}
            />
          ) : (datasetsQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              title="No uploaded datasets"
              description={
                ENV.USE_MOCK
                  ? "No datasets are stored in frontend mock mode. Connect the live FastAPI backend to upload and manage datasets."
                  : "Upload a .h5 or .csv file above to validate and store it for Deep Learning Analytics."
              }
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b border-border text-left text-muted-foreground">
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 pr-3">Filename</th>
                    <th className="py-2 pr-3">Validation</th>
                    <th className="py-2 pr-3">Uploaded</th>
                    <th className="py-2">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {datasetsQuery.data!.items.map((ds) => (
                    <tr key={ds.dataset_id} className="border-b border-border/60">
                      <td className="py-2.5 pr-3 font-medium text-foreground">
                        {ds.name}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                        {ds.filename}
                      </td>
                      <td className="py-2.5 pr-3 font-mono">
                        {ds.validation?.columns?.join(", ") ?? "--"}{" "}
                        {ds.validation?.estimated_sampling_rate_hz
                          ? `(${ds.validation.estimated_sampling_rate_hz} Hz)`
                          : ""}
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-muted-foreground">
                        {formatUtcTimestamp(ds.uploaded_at)}
                      </td>
                      <td className="py-2.5">
                        <Badge className="border-blue-500/40 bg-blue-500/10 text-blue-700 dark:text-blue-300">
                          {ds.source}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

