import { useMutation } from "@tanstack/react-query";
import { api, normalizeApiError, type BoschRecordingInferencePayload } from "@/api";
import { useToast } from "./useToast";

export function useBoschRecordingInference() {
  const { toast } = useToast();

  return useMutation({
    mutationFn: (payload: BoschRecordingInferencePayload) =>
      api.runBoschRecordingInference(payload),
    onError: (err) => {
      const normalized = normalizeApiError(err, false);
      if (normalized.status === 503 || normalized.code === "MODEL_UNAVAILABLE") {
        toast({
          variant: "warning",
          title: "Model unavailable",
          description: normalized.message,
        });
        return;
      }
      if (normalized.status === 403 || normalized.code === "PATH_TRAVERSAL_REJECTED") {
        toast({
          variant: "error",
          title: "Path rejected",
          description: normalized.message,
        });
        return;
      }
      if (normalized.status === 404 || normalized.code === "RECORDING_NOT_FOUND") {
        toast({
          variant: "warning",
          title: "Recording not found",
          description: normalized.message,
        });
        return;
      }
      toast({
        variant: "error",
        title: `Recording inference failed (${normalized.code})`,
        description: normalized.message,
      });
    },
  });
}
