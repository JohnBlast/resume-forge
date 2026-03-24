import { api } from "./client";
import type {
  BulletBankEntry,
  BulletBankEntryCreate,
  BulletBankEntryUpdate,
  BulletBankImportResult,
  BulkUpdateRolePayload,
} from "@/types";

export const bulletBankApi = {
  list: () => api.get<BulletBankEntry[]>("/bullet-bank").then((r) => r.data),
  get: (id: string) => api.get<BulletBankEntry>(`/bullet-bank/${id}`).then((r) => r.data),
  create: (data: BulletBankEntryCreate) =>
    api.post<BulletBankEntry>("/bullet-bank", data).then((r) => r.data),
  update: (id: string, data: BulletBankEntryUpdate) =>
    api.put<BulletBankEntry>(`/bullet-bank/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/bullet-bank/${id}`),
  import: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api
      .post<BulletBankImportResult>("/bullet-bank/import", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      .then((r) => r.data);
  },
  downloadTemplate: () =>
    api.get("/bullet-bank/template", { responseType: "blob" }).then((r) => r.data),
  bulkAdd: (data: {
    company: string;
    job_title: string;
    date_range?: string | null;
    bullet_lines: string[];
  }) =>
    api.post<{ created: unknown[]; count: number }>("/bullet-bank/bulk-add", data).then((r) => r.data),
  bulkUpdateRole: (data: BulkUpdateRolePayload) =>
    api.put<{ updated: number }>("/bullet-bank/bulk-update", data).then((r) => r.data),
  bulkDelete: (bulletIds: string[]) =>
    api.post<{ deleted: number }>("/bullet-bank/bulk-delete", { bullet_ids: bulletIds }).then((r) => r.data),
};
