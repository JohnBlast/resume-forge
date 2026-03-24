import { api } from "./client";
import type {
  QAGenerateRequest,
  QAGenerateResponse,
  QAGetResponse,
  QAResultPatchRequest,
  QAQuestionResult,
  ToneProfile,
} from "@/types";

export const qaGeneratorApi = {
  generate: (appId: string, versionId: string, body: QAGenerateRequest) =>
    api
      .post<QAGenerateResponse>(
        `/applications/${appId}/versions/${versionId}/qa/generate`,
        body,
        { timeout: 300_000 }
      )
      .then((r) => r.data),

  deleteSession: (appId: string, versionId: string) =>
    api
      .delete(`/applications/${appId}/versions/${versionId}/qa`)
      .then(() => undefined),

  getSession: (appId: string, versionId: string) =>
    api
      .get<QAGetResponse>(`/applications/${appId}/versions/${versionId}/qa`)
      .then((r) => r.data),

  regenerate: (appId: string, versionId: string, resultId: string) =>
    api
      .post<QAQuestionResult>(
        `/applications/${appId}/versions/${versionId}/qa/regenerate/${resultId}`,
        undefined,
        { timeout: 180_000 } // Multiple LLM calls (generate + polish + tone adapt)
      )
      .then((r) => r.data),

  patchResult: (
    appId: string,
    versionId: string,
    resultId: string,
    body: QAResultPatchRequest
  ) =>
    api
      .patch<QAQuestionResult>(
        `/applications/${appId}/versions/${versionId}/qa/results/${resultId}`,
        body
      )
      .then((r) => r.data),

  extractTone: (writingSample: string) =>
    api
      .post<{ tone_profile: ToneProfile }>("/qa/extract-tone", {
        writing_sample: writingSample,
      }, { timeout: 120_000 }) // LLM call for tone analysis
      .then((r) => r.data),
};
