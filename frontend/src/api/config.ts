import { api } from "./client";

export interface AppConfig {
  product_mode?: string;
}

export const configApi = {
  get: () => api.get<AppConfig>("/config").then((r) => r.data),
};
