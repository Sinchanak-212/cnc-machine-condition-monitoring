import { useMutation } from "@tanstack/react-query";
import { api, normalizeApiError, type InferenceRunPayload } from "@/api";
import { useToast } from "./useToast";

export function useInference() {
  const { toast } = useToast();

  return useMutation({
    mutationFn: (payload: InferenceRunPayload) => api.runInference(payload),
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
      toast({
        variant: "error",
        title: `Inference failed (${normalized.code})`,
        description: normalized.message,
      });
    },
  });
}

