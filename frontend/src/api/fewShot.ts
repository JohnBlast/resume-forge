import { api } from "./client";
import type {
  FewShotExample,
  FewShotExampleCreate,
  FewShotExampleUpdate,
} from "@/types";

export const fewShotApi = {
  list: () => api.get<FewShotExample[]>("/few-shot-examples").then((r) => r.data),
  create: (data: FewShotExampleCreate) =>
    api.post<FewShotExample>("/few-shot-examples", data).then((r) => r.data),
  update: (id: string, data: FewShotExampleUpdate) =>
    api.put<FewShotExample>(`/few-shot-examples/${id}`, data).then((r) => r.data),
  delete: (id: string) => api.delete(`/few-shot-examples/${id}`),
};
