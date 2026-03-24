import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { bulletBankApi } from "@/api";
import type {
  BulletBankEntryCreate,
  BulletBankEntryUpdate,
} from "@/types";

export function useBulletBank() {
  return useQuery({
    queryKey: ["bullet-bank"],
    queryFn: bulletBankApi.list,
  });
}

export function useCreateBullet() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: BulletBankEntryCreate) => bulletBankApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      toast.success("Bullet added");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateBullet() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: BulletBankEntryUpdate }) =>
      bulletBankApi.update(id, data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      toast.success("Bullet updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDeleteBullet() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => bulletBankApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      toast.success("Bullet deleted");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useBulkUpdateRole() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: bulletBankApi.bulkUpdateRole,
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      toast.success(`Updated ${data.updated} bullet${data.updated !== 1 ? "s" : ""}`);
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useBulkDelete() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: bulletBankApi.bulkDelete,
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      toast.success(`Deleted ${data.deleted} bullet${data.deleted !== 1 ? "s" : ""}`);
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useImportBullets() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => bulletBankApi.import(file),
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      const total = data.imported_count + data.rejected_count;
      if (data.rejected_count > 0) {
        toast.success(`Imported ${data.imported_count}/${total} bullets. ${data.rejected_count} had errors.`);
      } else {
        toast.success(`Imported ${data.imported_count} bullets`);
      }
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
