import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { fewShotApi } from "@/api";
import type { FewShotExampleCreate, FewShotExampleUpdate } from "@/types";

export function useFewShotExamples() {
  return useQuery({
    queryKey: ["few-shot"],
    queryFn: fewShotApi.list,
  });
}

export function useCreateFewShot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: FewShotExampleCreate) => fewShotApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["few-shot"] });
      toast.success("Example added");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateFewShot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: FewShotExampleUpdate }) =>
      fewShotApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["few-shot"] });
      toast.success("Example updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDeleteFewShot() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => fewShotApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["few-shot"] });
      toast.success("Example deleted");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
