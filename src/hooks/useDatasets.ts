import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, normalizeApiError } from "@/api";
import { queryKeys } from "./queryKeys";
import { useToast } from "./useToast";

export function useDatasets() {
  return useQuery({
    queryKey: queryKeys.datasets,
    queryFn: ({ signal }) => api.getDatasets(signal),
  });
}

export function useUploadDataset() {
  const queryClient = useQueryClient();
  const { toast } = useToast();

  return useMutation({
    mutationFn: ({
      formData,
      onProgress,
    }: {
      formData: FormData;
      onProgress?: (percent: number) => void;
    }) => api.uploadDataset(formData, onProgress),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.datasets });
      toast({
        variant: "success",
        title: "Dataset uploaded & validated",
        description: `${res.dataset.name} stored for offline DL analytics.`,
      });
    },
    onError: (err) => {
      const normalized = normalizeApiError(err, false);
      toast({
        variant: "error",
        title: `Upload failed (${normalized.code})`,
        description: normalized.message,
      });
    },
  });
}

