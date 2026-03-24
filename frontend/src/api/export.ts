import { api } from "./client";
import type {
  ExportToDocsResponse,
  GoogleAuthUrlResponse,
  GoogleAuthStatusResponse,
} from "@/types";

export const exportApi = {
  getGoogleAuthUrl: () =>
    api.get<GoogleAuthUrlResponse>("/auth/google").then((r) => r.data),

  getGoogleAuthStatus: () =>
    api.get<GoogleAuthStatusResponse>("/auth/google/status").then((r) => r.data),

  disconnectGoogle: () => api.post<{ status: string }>("/auth/google/disconnect").then((r) => r.data),

  exportToDocs: (appId: string, versionId: string, options?: { skillsMode?: string }) =>
    api
      .post<ExportToDocsResponse>(
        `/applications/${appId}/versions/${versionId}/export-to-docs`,
        null,
        {
          timeout: 120_000,
          params: { skills_mode: options?.skillsMode ?? "keep" },
        }
      )
      .then((r) => r.data),
};
