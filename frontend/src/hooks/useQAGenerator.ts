import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { qaGeneratorApi } from "@/api/qaGenerator";
import type { QAGenerateRequest, QAResultPatchRequest } from "@/types";

const PENDING_MAX_MS = 15 * 60 * 1000;

export const QA_PENDING_KEY = (appId: string) => `rf-qa-pending:${appId}`;

export const QA_DRAFT_KEY = (appId: string, versionId: string) => `rf-qa-draft:${appId}:${versionId}`;

export type QAPendingPayload = { versionId: string; startedAt: number };

export function readQAPending(appId: string): QAPendingPayload | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(QA_PENDING_KEY(appId));
    if (!raw) return null;
    const p = JSON.parse(raw) as QAPendingPayload;
    if (!p.versionId || typeof p.startedAt !== "number") return null;
    if (Date.now() - p.startedAt > PENDING_MAX_MS) {
      sessionStorage.removeItem(QA_PENDING_KEY(appId));
      return null;
    }
    return p;
  } catch {
    return null;
  }
}

export function writeQAPending(appId: string, versionId: string) {
  if (typeof window === "undefined") return;
  sessionStorage.setItem(
    QA_PENDING_KEY(appId),
    JSON.stringify({ versionId, startedAt: Date.now() } satisfies QAPendingPayload)
  );
}

export function clearQAPending(appId: string) {
  if (typeof window === "undefined") return;
  sessionStorage.removeItem(QA_PENDING_KEY(appId));
}

/** Re-render periodically while sessionStorage has a Q&A pending flag (covers refresh mid-request). */
export function useQAPendingPoll(appId: string | undefined): boolean {
  const [has, setHas] = useState(false);
  useEffect(() => {
    if (!appId) {
      setHas(false);
      return;
    }
    const tick = () => setHas(readQAPending(appId) != null);
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [appId]);
  return has;
}

export function useQASession(appId: string | undefined, versionId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ["qa", appId, versionId],
    queryFn: async () => {
      try {
        return await qaGeneratorApi.getSession(appId!, versionId!);
      } catch (e: unknown) {
        const msg = e instanceof Error ? e.message : String(e);
        if (msg.includes("404") || msg.includes("No Q&A session")) {
          return null;
        }
        throw e;
      }
    },
    enabled: !!appId && !!versionId && enabled,
    retry: false,
    refetchInterval: (q) => {
      if (!appId || !versionId) return false;
      const p = readQAPending(appId);
      if (!p || p.versionId !== versionId) return false;
      const rowCount = q.state.data?.questions?.length ?? 0;
      if (rowCount > 0) return false;
      if (Date.now() - p.startedAt > PENDING_MAX_MS) return false;
      return 3000;
    },
  });
}

export function useQAGenerate(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: ["qa", appId, "generate", versionId],
    mutationFn: (body: QAGenerateRequest) => qaGeneratorApi.generate(appId, versionId, body),
    retry: false,
    onMutate: () => {
      writeQAPending(appId, versionId);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qa", appId, versionId] });
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success("Answers generated");
    },
    onError: (e: Error) => toast.error(e.message || "Generation failed"),
    onSettled: () => {
      clearQAPending(appId);
    },
  });
}

export function useQARegenerate(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: ["qa", appId, "regenerate"],
    mutationFn: (resultId: string) => qaGeneratorApi.regenerate(appId, versionId, resultId),
    retry: false,
    onMutate: () => {
      writeQAPending(appId, versionId);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qa", appId, versionId] });
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success("Answer regenerated");
    },
    onError: (e: Error) => toast.error(e.message || "Regenerate failed"),
    onSettled: () => {
      clearQAPending(appId);
    },
  });
}

export function useQAClearSession(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => qaGeneratorApi.deleteSession(appId, versionId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qa", appId, versionId] });
      toast.success("Q&A cleared");
    },
    onError: (e: Error) => toast.error(e.message || "Failed to clear Q&A"),
  });
}

export function useQAPatchResult(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ resultId, body }: { resultId: string; body: QAResultPatchRequest }) =>
      qaGeneratorApi.patchResult(appId, versionId, resultId, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["qa", appId, versionId] });
    },
  });
}

export function useExtractTone() {
  return useMutation({
    mutationFn: (writingSample: string) => qaGeneratorApi.extractTone(writingSample),
    onError: (e: Error) => toast.error(e.message || "Tone analysis failed"),
  });
}
