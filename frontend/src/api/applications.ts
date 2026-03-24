import { api } from "./client";
import type {
  Application,
  ApplicationCreate,
  ApplicationUpdate,
  VersionSummary,
  VersionDetail,
  VersionSaveRequest,
  GenerateRequest,
  GenerateResponse,
  ExtractJdResponse,
  CheckerResponse,
  HRReport,
  ATSResult,
  VerifyGapAddressedResponse,
  BaselineComparisonSnapshot,
} from "@/types";
import type { LlmUsageSummary } from "@/types/llmUsage";

export const applicationsApi = {
  list: (archived?: boolean) =>
    api
      .get<Application[]>("/applications", {
        params: archived ? { archived: "true" } : undefined,
      })
      .then((r) => r.data),
  get: (id: string) => api.get<Application>(`/applications/${id}`).then((r) => r.data),

  getLlmUsage: (appId: string) =>
    api.get<LlmUsageSummary>(`/applications/${appId}/llm-usage`).then((r) => r.data),
  create: (data: ApplicationCreate) =>
    api.post<Application>("/applications", data).then((r) => r.data),
  update: (id: string, data: ApplicationUpdate) =>
    api.put<Application>(`/applications/${id}`, data).then((r) => r.data),
  reorder: (status: string, applicationIds: string[]) =>
    api.post("/applications/reorder", { status, application_ids: applicationIds }),
  delete: (id: string) => api.delete(`/applications/${id}`),

  listVersions: (appId: string) =>
    api.get<VersionSummary[]>(`/applications/${appId}/versions`).then((r) => r.data),
  getVersion: (appId: string, versionId: string) =>
    api.get<VersionDetail>(`/applications/${appId}/versions/${versionId}`).then((r) => r.data),

  saveVersion: (appId: string, data: VersionSaveRequest) =>
    api.post<VersionDetail>(`/applications/${appId}/versions`, data).then((r) => r.data),

  revertVersion: (appId: string, sourceVersionId: string) =>
    api
      .post<VersionSummary>(
        `/applications/${appId}/versions/from/${sourceVersionId}/revert`
      )
      .then((r) => r.data),

  generate: (appId: string, data: GenerateRequest) =>
    api
      .post<GenerateResponse>(`/applications/${appId}/generate`, data, {
        timeout: 180_000, // 3 min — LLM can take 60–120s; no company profile tends to run longer
      })
      .then((r) => r.data),

  extractJd: (appId: string, data: { jd_text: string }) =>
    api
      .post<ExtractJdResponse>(`/applications/${appId}/extract`, data, {
        timeout: 120_000,
      })
      .then((r) => r.data),

  postDecision: (appId: string, versionId: string) =>
    api
      .post<{
        decision: string;
        reason: string;
        ats_score: number | null;
        hr_score: number | null;
      }>(`/applications/${appId}/versions/${versionId}/decision`)
      .then((r) => r.data),

  applyRecommendation: (
    appId: string,
    versionId: string,
    data: { recommendation_index: number; selected_bullet_id: string }
  ) =>
    api
      .post<{ rewritten_text: string; success: boolean }>(
        `/applications/${appId}/versions/${versionId}/apply-recommendation`,
        data,
        { timeout: 120_000 }
      )
      .then((r) => r.data),

  recordFeedback: (data: { event_type: string; payload?: Record<string, unknown> }) =>
    api.post<{ ok: boolean }>("/feedback/events", data).then((r) => r.data),

  check: (appId: string, versionId: string) =>
    api
      .post<CheckerResponse>(
        `/applications/${appId}/versions/${versionId}/check`,
        undefined,
        { timeout: 180_000 } // LLM + NLI can take 60–120s
      )
      .then((r) => r.data),

  review: (appId: string, versionId: string) =>
    api
      .post<HRReport>(
        `/applications/${appId}/versions/${versionId}/review`,
        undefined,
        { timeout: 180_000 } // LLM call can take 60–120s
      )
      .then((r) => r.data),

  getATSScore: (
    appId: string,
    versionId: string,
    opts?: { bullet_source?: "tailored" | "as_is" }
  ) =>
    api
      .get<ATSResult>(`/applications/${appId}/versions/${versionId}/ats-score`, {
        params:
          opts?.bullet_source && opts.bullet_source !== "tailored"
            ? { bullet_source: opts.bullet_source }
            : undefined,
      })
      .then((r) => r.data),

  consistencyCheck: (appId: string, versionId: string) =>
    api
      .post<{ baseline_version_id: string; new_version_id: string; divergences: unknown[] }>(
        `/applications/${appId}/versions/${versionId}/consistency-check`,
        undefined,
        { timeout: 180_000 } // Runs full generation (60–120s)
      )
      .then((r) => r.data),

  improveBullet: (
    appId: string,
    versionId: string,
    data: { selected_bullet_id: string; instructions?: string }
  ) =>
    api
      .post<{ rewritten_text: string; success: boolean }>(
        `/applications/${appId}/versions/${versionId}/improve-bullet`,
        data,
        { timeout: 120_000 } // LLM call can take 30–60s
      )
      .then((r) => r.data),

  dismissCheckerFlag: (appId: string, versionId: string, selectedBulletId: string) =>
    api
      .post(`/applications/${appId}/versions/${versionId}/bullets/${selectedBulletId}/dismiss-flag`)
      .then((r) => r.data),

  addBulletFromGap: (
    appId: string,
    versionId: string,
    data: {
      gap_index?: number;
      bullet_id?: string;
      placement_role_company?: string;
      placement_role_title?: string;
      placement_date_range?: string | null;
      resume_bullet_text?: string | null;
    }
  ) =>
    api
      .post<VersionSummary>(
        `/applications/${appId}/versions/${versionId}/add-bullet-from-gap`,
        data
      )
      .then((r) => r.data),

  verifyGapAddressed: (
    appId: string,
    versionId: string,
    data: { gap_index: number; bullet_text?: string | null }
  ) =>
    api
      .post<VerifyGapAddressedResponse>(
        `/applications/${appId}/versions/${versionId}/verify-gap-addressed`,
        data,
        { timeout: 120_000 } // LLM verification call
      )
      .then((r) => r.data),

  reviewBaseline: (appId: string, versionId: string) =>
    api
      .post<HRReport>(
        `/applications/${appId}/versions/${versionId}/review-baseline`,
        undefined,
        { timeout: 180_000 }
      )
      .then((r) => r.data),

  runComparison: (appId: string, versionId: string) =>
    api
      .post<BaselineComparisonSnapshot>(
        `/applications/${appId}/versions/${versionId}/baseline-comparison`,
        undefined,
        { timeout: 300_000 }
      )
      .then((r) => r.data),
};
