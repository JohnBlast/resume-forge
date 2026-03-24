import { api } from "./client";

export interface TaskConfig {
  provider: string;
  model: string;
  temperature: number;
  max_tokens: number;
}

export type ModelConfig = Record<string, TaskConfig>;

export const modelConfigApi = {
  get: () => api.get<ModelConfig>("/model-config").then((r) => r.data),
  update: (task: string, data: Partial<TaskConfig>) =>
    api.put<TaskConfig>(`/model-config/${task}`, data).then((r) => r.data),
  reset: (task?: string) =>
    api
      .post<ModelConfig>("/model-config/reset", null, {
        params: task ? { task } : undefined,
      })
      .then((r) => r.data),
};
