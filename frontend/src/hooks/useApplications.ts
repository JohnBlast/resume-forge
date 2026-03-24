import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { applicationsApi } from "@/api";
import { recordFeedbackEvent } from "@/utils/feedback";
import { useProfile } from "@/hooks/useProfile";
import { useGenerationStore } from "@/stores/generationStore";
import { useOperationStore } from "@/stores/operationStore";
import type {
  ApplicationCreate,
  ApplicationUpdate,
  GenerateRequest,
  VersionDetail,
  VersionSaveRequest,
} from "@/types";

export function useApplications(includeArchived = false) {
  const reconcileFromServer = useGenerationStore((s) => s.reconcileFromServer);
  return useQuery({
    queryKey: ["applications", includeArchived],
    queryFn: async () => {
      const apps = await applicationsApi.list(includeArchived);
      reconcileFromServer(apps);
      return apps;
    },
  });
}

export function useApplication(id: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ["applications", id],
    queryFn: () => applicationsApi.get(id!),
    enabled: !!id && enabled,
  });
}

export function useApplicationVersions(
  appId: string | undefined,
  enabled = true,
  refetchInterval?: number | false,
) {
  return useQuery({
    queryKey: ["applications", appId, "versions"],
    queryFn: () => applicationsApi.listVersions(appId!),
    enabled: !!appId && enabled,
    refetchInterval,
  });
}

export function useApplicationVersion(
  appId: string | undefined,
  versionId: string | undefined,
  enabled = true,
  refetchInterval?: number | false
) {
  return useQuery({
    queryKey: ["applications", appId, "versions", versionId],
    queryFn: () => applicationsApi.getVersion(appId!, versionId!),
    enabled: !!appId && !!versionId && enabled,
    refetchInterval,
  });
}

export function useCreateApplication() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: ApplicationCreate) => applicationsApi.create(data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Application created");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useUpdateApplication() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: ApplicationUpdate }) =>
      applicationsApi.update(id, data),
    onMutate: async ({ id, data }) => {
      await qc.cancelQueries({ queryKey: ["applications"] });
      const previous = qc.getQueriesData({ queryKey: ["applications"] });
      for (const [queryKey, oldData] of previous) {
        if (Array.isArray(oldData)) {
          const updated = oldData.map((a) =>
            a.application_id === id ? { ...a, ...data } : a
          );
          qc.setQueryData(queryKey, updated);
        }
      }
      return { previous };
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        context.previous.forEach(([queryKey, data]) =>
          qc.setQueryData(queryKey, data)
        );
      }
      toast.error("Failed to update");
    },
    onSettled: (_, __, vars) => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["applications", vars.id] });
    },
    onSuccess: () => {
      toast.success("Application updated");
    },
  });
}

export function useReorderApplications() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ status, applicationIds }: { status: string; applicationIds: string[] }) =>
      applicationsApi.reorder(status, applicationIds),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Order updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useArchiveApplication() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, archived }: { id: string; archived: boolean }) =>
      applicationsApi.update(id, { is_archived: archived }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Application updated");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDeleteApplication() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => applicationsApi.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Application deleted");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useSaveVersion(appId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: VersionSaveRequest) => applicationsApi.saveVersion(appId, data),
    onSuccess: (detail: VersionDetail) => {
      qc.setQueryData(["applications", appId, "versions", detail.version_id], detail);
      qc.invalidateQueries({ queryKey: ["applications", appId, "versions"], exact: true });
      qc.invalidateQueries({ queryKey: ["applications", appId] });
      qc.invalidateQueries({ queryKey: ["applications"] });
      toast.success("Version saved");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useGenerate(appId: string) {
  const qc = useQueryClient();
  const { addGenerating, removeGenerating } = useGenerationStore();
  return useMutation({
    mutationKey: ["generate", appId],
    mutationFn: (data: GenerateRequest) => applicationsApi.generate(appId, data),
    retry: false,
    onMutate: () => {
      const previous = qc.getQueriesData({ queryKey: ["applications"] });
      let baselineVersionId: string | null = null;
      for (const [, oldData] of previous) {
        if (!Array.isArray(oldData)) continue;
        const found = oldData.find((a) => a?.application_id === appId);
        if (found) {
          baselineVersionId = found.latest_version_id ?? null;
          break;
        }
      }
      addGenerating(appId, baselineVersionId);
    },
    onSuccess: async (result) => {
      recordFeedbackEvent({
        event_type: "generation_completed",
        payload: { application_id: appId, version_id: result.version_id },
      });
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["applications"] }),
        qc.invalidateQueries({ queryKey: ["applications", appId] }),
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] }),
        qc.invalidateQueries({ queryKey: ["llm-usage", appId] }),
      ]);
      await qc.prefetchQuery({
        queryKey: ["applications", appId, "versions", result.version_id],
        queryFn: () => applicationsApi.getVersion(appId, result.version_id),
      });
      toast.success("Recommendations generated");
    },
    onError: (e: Error) => {
      const msg = /already in progress/i.test(e.message) ? "Generation already in progress" : e.message;
      toast.error(msg);
    },
    onSettled: () => removeGenerating(appId),
  });
}

export function useExtractJd(appId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (jd_text: string) => applicationsApi.extractJd(appId, { jd_text }),
    retry: false,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["applications", appId] });
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success("JD requirements extracted");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function usePostDecision(appId: string, versionId: string) {
  return useMutation({
    mutationFn: () => applicationsApi.postDecision(appId, versionId),
    retry: false,
    onSuccess: (data) => {
      toast.success(`${data.decision.replace(/_/g, " ")} — ${data.reason}`, { duration: 6000 });
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useCheck(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => applicationsApi.check(appId, versionId),
    retry: false,
    onMutate: () => add(appId, "check"),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] }),
      ]);
      toast.success("Checker complete");
      remove(appId, "check");
    },
    onError: (e: Error) => {
      toast.error(e.message);
      remove(appId, "check");
    },
  });
}

export function useReview(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => applicationsApi.review(appId, versionId),
    retry: false,
    onMutate: () => add(appId, "review"),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["applications", appId] }),
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] }),
      ]);
      toast.success("HR review complete");
      remove(appId, "review");
    },
    onError: (e: Error) => {
      toast.error(e.message);
      remove(appId, "review");
    },
  });
}

export function useATSScore(
  appId: string,
  versionId: string,
  enabled = true,
  bulletSource: "tailored" | "as_is" = "tailored"
) {
  return useQuery({
    queryKey: ["applications", appId, "versions", versionId, "ats-score", bulletSource],
    queryFn: () =>
      applicationsApi.getATSScore(appId, versionId, {
        bullet_source: bulletSource,
      }),
    enabled: !!appId && !!versionId && enabled,
  });
}

export function useImproveBullet(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { selected_bullet_id: string; instructions?: string }) =>
      applicationsApi.improveBullet(appId, versionId, data),
    retry: false,
    onSuccess: (_, __, ___) => {
      qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] });
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success("Bullet improved");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useAddBulletFromGap(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    retry: false,
    mutationFn: (data: {
      gap_index?: number;
      bullet_id?: string;
      placement_role_company?: string;
      placement_role_title?: string;
      placement_date_range?: string | null;
      resume_bullet_text?: string | null;
    }) => applicationsApi.addBulletFromGap(appId, versionId, data),
    onSuccess: (summary, _, __) => {
      qc.invalidateQueries({ queryKey: ["applications", appId] });
      qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] });
      qc.invalidateQueries({ queryKey: ["applications", appId, "versions", summary.version_id] });
      qc.invalidateQueries({ queryKey: ["bullet-bank"] });
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success("Bullet added to recommendations");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useVerifyGapAddressed(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    retry: false,
    mutationFn: (data: { gap_index: number; bullet_text?: string | null }) =>
      applicationsApi.verifyGapAddressed(appId, versionId, data),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      toast.success(r.addressed ? "AI: likely addresses gap" : "AI: review suggested");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useDismissCheckerFlag(appId: string, versionId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (selectedBulletId: string) =>
      applicationsApi.dismissCheckerFlag(appId, versionId, selectedBulletId),
    onSuccess: (_, selectedBulletId) => {
      recordFeedbackEvent({
        event_type: "checker_flag_dismissed",
        payload: {
          application_id: appId,
          version_id: versionId,
          selected_bullet_id: selectedBulletId,
        },
      });
      qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] });
      toast.success("Flag dismissed");
    },
    onError: (e: Error) => toast.error(e.message),
  });
}

export function useConsistencyCheck(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => applicationsApi.consistencyCheck(appId, versionId),
    retry: false,
    onMutate: () => add(appId, "consistency"),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] }),
        qc.invalidateQueries({ queryKey: ["llm-usage", appId] }),
      ]);
      toast.success("Consistency check complete");
      remove(appId, "consistency");
    },
    onError: (e: Error) => {
      toast.error(e.message);
      remove(appId, "consistency");
    },
  });
}

export function useBulkCheck() {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: (items: Array<{ appId: string; versionId: string }>) =>
      Promise.all(
        items.map(({ appId, versionId }) => applicationsApi.check(appId, versionId))
      ),
    retry: false,
    onMutate: (items) => items.forEach(({ appId }) => add(appId, "check")),
    onSuccess: (_, items) => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      items.forEach(({ appId, versionId }) => {
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] });
        qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      });
      toast.success(`${items.length} checker${items.length > 1 ? "s" : ""} complete`);
    },
    onError: (e: Error) => toast.error(e.message),
    onSettled: (_, __, items = []) =>
      items.forEach(({ appId }) => remove(appId, "check")),
  });
}

export function useBulkReview() {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: (items: Array<{ appId: string; versionId: string }>) =>
      Promise.all(items.map(({ appId, versionId }) => applicationsApi.review(appId, versionId))),
    retry: false,
    onMutate: (items) => items.forEach(({ appId }) => add(appId, "review")),
    onSuccess: (_, items) => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      items.forEach(({ appId, versionId }) => {
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] });
        qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      });
      toast.success(`${items.length} HR review${items.length > 1 ? "s" : ""} complete`);
    },
    onError: (e: Error) => toast.error(e.message),
    onSettled: (_, __, items = []) =>
      items.forEach(({ appId }) => remove(appId, "review")),
  });
}

export function useBulkConsistencyCheck() {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: (items: Array<{ appId: string; versionId: string }>) =>
      Promise.all(
        items.map(({ appId, versionId }) => applicationsApi.consistencyCheck(appId, versionId))
      ),
    retry: false,
    onMutate: (items) => items.forEach(({ appId }) => add(appId, "consistency")),
    onSuccess: (_, items) => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      items.forEach(({ appId }) => {
        qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] });
        qc.invalidateQueries({ queryKey: ["llm-usage", appId] });
      });
      toast.success(`${items.length} consistency check${items.length > 1 ? "s" : ""} complete`);
    },
    onError: (e: Error) => toast.error(e.message),
    onSettled: (_, __, items = []) =>
      items.forEach(({ appId }) => remove(appId, "consistency")),
  });
}

export function useReviewBaseline(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => applicationsApi.reviewBaseline(appId, versionId),
    retry: false,
    onMutate: () => add(appId, "review"),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["applications", appId] });
      toast.success("Baseline HR review complete");
      remove(appId, "review");
    },
    onError: (e: Error) => {
      toast.error(e.message);
      remove(appId, "review");
    },
  });
}

/** Auto-run baseline comparison after generation (2 HR reviews + ATS + verdict). */
export function useBaselineComparison(appId: string, versionId: string) {
  const qc = useQueryClient();
  const { add, remove } = useOperationStore();
  return useMutation({
    mutationFn: () => {
      if (!appId?.trim() || !versionId?.trim()) {
        throw new Error("Missing application or version");
      }
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] mutationFn start", { appId, versionId });
      }
      return applicationsApi.runComparison(appId, versionId);
    },
    retry: false,
    onMutate: () => {
      add(appId, "comparison");
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] onMutate | added comparison op", { appId });
      }
    },
    onSuccess: async () => {
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] onSuccess | invalidating queries", { appId, versionId });
      }
      try {
        await Promise.all([
          qc.invalidateQueries({ queryKey: ["applications", appId] }),
          qc.invalidateQueries({ queryKey: ["applications", appId, "versions"] }),
          qc.invalidateQueries({ queryKey: ["llm-usage", appId] }),
          ...(versionId
            ? [qc.invalidateQueries({ queryKey: ["applications", appId, "versions", versionId] })]
            : []),
        ]);
      } catch {
        /* Cache invalidation failed — comparison API still succeeded; onSettled clears the banner */
      }
      toast.success("Resume comparison complete (ATS & JD coverage)");
    },
    onError: (e: Error) => {
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] onError", { appId, message: e.message });
      }
      toast.error(e.message);
    },
    onSettled: () => {
      remove(appId, "comparison");
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] onSettled | remove comparison op", { appId });
      }
    },
  });
}

/** Profile has a baseline file and this application uses it as generation reference — show baseline HR UI. */
export function useBaselineComparisonEnabled(appId: string | undefined) {
  const { data: profile, isSuccess: profileOk } = useProfile();
  const { data: app, isSuccess: appOk } = useApplication(appId);
  const hasFile = !!(profile?.baseline_original_filename);
  const toggled = app?.use_baseline_comparison ?? false;
  const ready = profileOk && appOk && !!appId;
  const showBaselineUi = ready && hasFile && toggled;
  return { showBaselineUi, profile, app };
}
