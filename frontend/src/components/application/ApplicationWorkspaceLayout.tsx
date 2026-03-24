import { useState, useEffect, useMemo, useRef } from "react";
import { Outlet, useNavigate, useParams, NavLink } from "react-router-dom";
import { ChevronDown, ChevronUp, FileText, Loader2, Pencil } from "lucide-react";
import { useIsMutating } from "@tanstack/react-query";
import {
  useApplication,
  useApplicationVersions,
  useApplicationVersion,
  useBaselineComparison,
  useBaselineComparisonEnabled,
} from "@/hooks/useApplications";
import { readQAPending, useQAPendingPoll } from "@/hooks/useQAGenerator";
import { useGenerationStore } from "@/stores/generationStore";
import { useOperationStore } from "@/stores/operationStore";
import JDInput from "./JDInput";
import LlmUsagePanel from "./LlmUsagePanel";
import { cn } from "@/utils/cn";
import { PageLoadingSkeleton } from "@/components/common/Skeleton";
import type { ApplicationWorkspaceOutletContext } from "./workspaceOutletContext";

export default function ApplicationWorkspaceLayout() {
  const { applicationId } = useParams<{ applicationId: string }>();
  const navigate = useNavigate();
  const { data: app, isLoading: appLoading } = useApplication(applicationId);
  const { showBaselineUi: hasBaseline } = useBaselineComparisonEnabled(applicationId);
  const isGeneratingForPoll = useGenerationStore((s) =>
    applicationId ? s.isGenerating(applicationId) : false
  );
  const removeGenerating = useGenerationStore((s) => s.removeGenerating);
  const generatingState = useGenerationStore((s) =>
    applicationId ? s.generatingByAppId[applicationId] : undefined
  );
  const { data: versions = [] } = useApplicationVersions(
    applicationId,
    true,
    isGeneratingForPoll ? 3000 : false, // Poll versions while generation is in progress
  );
  const [selectedVersionId, setSelectedVersionId] = useState<string | null>(null);

  const latestVersion = versions.length > 0 ? versions[0] : null;
  const currentVersionId = selectedVersionId ?? latestVersion?.version_id ?? null;
  const hasVersion = !!currentVersionId;
  const appIdForOps = app?.application_id;
  const hasReviewOp = useOperationStore((s) =>
    appIdForOps ? s.hasOp(appIdForOps, "review") : false
  );
  const hasCheckOp = useOperationStore((s) =>
    appIdForOps ? s.hasOp(appIdForOps, "check") : false
  );
  const hasComparisonOp = useOperationStore((s) =>
    appIdForOps ? s.hasOp(appIdForOps, "comparison") : false
  );
  const isOperationInProgressForPolling = useOperationStore((s) =>
    app ? s.isAnyInProgress(app.application_id) : false
  );
  const { data: versionForHr } = useApplicationVersion(
    applicationId,
    currentVersionId ?? undefined,
    !appLoading && !!applicationId && hasVersion,
    isOperationInProgressForPolling ? 2000 : false
  );
  const removeOp = useOperationStore((s) => s.remove);

  useEffect(() => {
    if (import.meta.env.DEV && appIdForOps) {
      console.debug("[baselineComparison] hasComparisonOp", { appId: appIdForOps, hasComparisonOp });
    }
  }, [appIdForOps, hasComparisonOp]);

  useEffect(() => {
    if (!app || !versionForHr) return;
    const appId = app.application_id;
    if (
      useOperationStore.getState().hasOp(appId, "review") &&
      versionForHr.hr_report != null
    ) {
      removeOp(appId, "review");
    }
    if (
      useOperationStore.getState().hasOp(appId, "check") &&
      versionForHr.checker_results != null
    ) {
      removeOp(appId, "check");
    }
    // Consistency: mutation completes synchronously; no version field to poll.
    // Stale ops cleared by operationStore.removeStale(5min) on load.
  }, [app?.application_id, versionForHr?.hr_report, versionForHr?.checker_results, removeOp]);

  // Detect generation completion after page refresh: if we're tracking a
  // generation and the latest version changed from the baseline, clear the
  // generating state and select the new version.
  useEffect(() => {
    if (!applicationId || !generatingState || !latestVersion) return;
    const baseline = generatingState.baselineVersionId;
    if (latestVersion.version_id !== baseline) {
      removeGenerating(applicationId);
      setSelectedVersionId(latestVersion.version_id);
      setJdExpanded(false);
    }
  }, [applicationId, generatingState, latestVersion?.version_id, removeGenerating]);

  const comparison = useBaselineComparison(applicationId ?? "", currentVersionId ?? "");
  const comparisonTriggeredRef = useRef<string | null>(null);

  useEffect(() => {
    if (comparison.isError) comparisonTriggeredRef.current = null;
  }, [comparison.isError]);

  // Clear orphaned comparison op when snapshot exists (e.g. persisted from previous session)
  useEffect(() => {
    if (appIdForOps && app?.baseline_comparison_snapshot && !comparison.isPending) {
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] orphan-clear | remove comparison op (snapshot exists)", {
          appId: appIdForOps,
          hasSnapshot: !!app?.baseline_comparison_snapshot,
        });
      }
      removeOp(appIdForOps, "comparison");
    }
  }, [appIdForOps, app?.baseline_comparison_snapshot, comparison.isPending, removeOp]);

  useEffect(() => {
    if (
      hasBaseline &&
      currentVersionId &&
      app &&
      !app.baseline_comparison_snapshot &&
      comparisonTriggeredRef.current !== currentVersionId &&
      !comparison.isPending
    ) {
      if (import.meta.env.DEV) {
        console.debug("[baselineComparison] trigger mutate", {
          appId: app.application_id,
          versionId: currentVersionId,
        });
      }
      comparisonTriggeredRef.current = currentVersionId;
      comparison.mutate();
    }
  }, [
    hasBaseline,
    currentVersionId,
    app?.baseline_comparison_snapshot,
    app?.application_id,
    comparison.isPending,
    comparison.mutate,
  ]);

  const hrScoreLabel =
    versionForHr?.hr_report != null
      ? `${Math.round(versionForHr.hr_report.overall_score)}`
      : "—";

  const hrTabPending = hasReviewOp;

  const [jdExpanded, setJdExpanded] = useState(true);

  useEffect(() => {
    if (hasVersion) setJdExpanded(false);
  }, [hasVersion]);

  const handleGenerateSuccess = (versionId: string) => {
    setSelectedVersionId(versionId);
    setJdExpanded(false);
  };

  const isGenerating = useGenerationStore((s) =>
    app ? s.isGenerating(app.application_id) : false
  );
  const isOperationInProgress = useOperationStore((s) =>
    app ? s.isAnyInProgress(app.application_id) : false
  );
  const generateMutationPending =
    useIsMutating({
      mutationKey: app ? ["generate", app.application_id] : ["generate", "__no_app__"],
    }) > 0;
  const showLoadingOverlay =
    isGenerating || isOperationInProgress || generateMutationPending;

  const appId = app?.application_id;
  const qaMutating =
    useIsMutating({
      predicate: (m) =>
        Array.isArray(m.options.mutationKey) &&
        m.options.mutationKey[0] === "qa" &&
        appId != null &&
        m.options.mutationKey[1] === appId,
    }) > 0;
  const qaPollPending = useQAPendingPoll(appId);
  const qaShowBanner =
    qaMutating || (qaPollPending && appId != null && readQAPending(appId) != null);

  const jdPreview = useMemo(() => {
    const t = (app?.jd_text || "").trim();
    if (!t) return null;
    const firstLine = t.split(/\n/)[0] || t;
    return firstLine.length > 80 ? firstLine.slice(0, 77) + "…" : firstLine;
  }, [app?.jd_text]);
  const [progressStage, setProgressStage] = useState(0);
  useEffect(() => {
    if (!showLoadingOverlay) {
      setProgressStage(0);
      return;
    }
    const id = setInterval(() => {
      setProgressStage((s) => s + 1);
    }, 5000);
    return () => clearInterval(id);
  }, [showLoadingOverlay]);

  const progressMessage = useMemo(() => {
    if (!showLoadingOverlay) return "";
    if (isGenerating) {
      const stages = [
        "Analyzing job description…",
        "Matching your bullets…",
        "Writing recommendations…",
        "Computing ATS score…",
      ];
      return stages[Math.min(progressStage, stages.length - 1)];
    }
    if (hasReviewOp || hasCheckOp) {
      const stages = ["Evaluating fit…", "Scoring categories…", "Writing assessment…"];
      return stages[Math.min(progressStage, stages.length - 1)];
    }
    return "Working…";
  }, [showLoadingOverlay, isGenerating, progressStage, hasReviewOp, hasCheckOp]);

  if (appLoading || !app) {
    return <PageLoadingSkeleton />;
  }

  const outletContext: ApplicationWorkspaceOutletContext = {
    app,
    versions,
    currentVersionId,
    setSelectedVersionId,
    jdExpanded,
    setJdExpanded,
    showLoadingOverlay,
    handleGenerateSuccess,
    hasBaseline,
    comparisonPending: hasComparisonOp,
  };

  const base = `/applications/${app.application_id}`;

  return (
    <div className="space-y-4 relative">
      {showLoadingOverlay && (
        <div
          className="rounded-xl bg-primary/10 border border-primary/30 text-sm shadow-sm overflow-hidden"
          aria-live="polite"
          aria-busy="true"
        >
          <div className="h-1 bg-primary/20 overflow-hidden">
            <div className="h-full bg-primary rounded-full animate-[progress_2s_ease-in-out_infinite]" style={{ width: "40%" }} />
          </div>
          <div className="flex flex-wrap items-center gap-3 px-4 py-3">
            <Loader2 className="w-5 h-5 text-primary animate-spin shrink-0" />
            <span className="font-semibold text-on-surface">{progressMessage || "Working…"}</span>
            <span className="text-on-surface-variant">
              View only — editing available when complete. You can still switch tabs.
            </span>
          </div>
        </div>
      )}

      {qaShowBanner && (
        <div
          className="flex flex-wrap items-center gap-3 px-4 py-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-sm"
          aria-live="polite"
          aria-busy="true"
        >
          <Loader2 className="w-5 h-5 text-amber-600 dark:text-amber-400 animate-spin shrink-0" />
          <span className="font-semibold text-on-surface">Q&A generation in progress</span>
          <span className="text-on-surface-variant">
            Answers are being produced in the background. Switch tabs if you like — open Q&A to see results when
            ready.
          </span>
        </div>
      )}

      {hasComparisonOp && (
        <div
          className="rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-sm shadow-sm overflow-hidden"
          aria-live="polite"
          aria-busy="true"
        >
          <div className="h-1 bg-indigo-500/20 overflow-hidden">
            <div
              className="h-full bg-indigo-500 rounded-full animate-[progress_2s_ease-in-out_infinite]"
              style={{ width: "40%" }}
            />
          </div>
          <div className="flex flex-wrap items-center gap-3 px-4 py-3">
            <Loader2 className="w-5 h-5 text-indigo-500 animate-spin shrink-0" />
            <span className="font-semibold text-on-surface">Comparing resumes (ATS)…</span>
            <span className="text-on-surface-variant">
              Computing ATS keyword match and JD requirement coverage for both resumes (no HR review). Usually under a
              minute.
            </span>
          </div>
        </div>
      )}

      <div className="flex items-center gap-4">
        <button
          type="button"
          onClick={() => navigate("/")}
          className="p-2 hover:bg-surface-container-low rounded-lg"
          aria-label="Back to dashboard"
        >
          ←
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="font-headline text-xl font-bold text-on-surface truncate">
            {app.company_name} — {app.role_title}
          </h1>
          <p className="text-sm text-on-surface-variant mt-0.5">
            Career coach: best bullets, summary, and skills for this job
          </p>
        </div>
      </div>

      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 overflow-hidden">
        <button
          type="button"
          onClick={() => setJdExpanded((e) => !e)}
          className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-container-low/80"
        >
          <span className="font-medium text-on-surface min-w-0 flex-1 truncate">
            Job description{" "}
            {hasVersion && !jdExpanded && jdPreview && (
              <span className="text-on-surface-variant font-normal">— {jdPreview}</span>
            )}
            {hasVersion && !jdExpanded && !jdPreview && (
              <span className="text-on-surface-variant font-normal">(expand to edit)</span>
            )}
          </span>
          {!jdExpanded && hasVersion && (
            <Pencil className="w-4 h-4 text-outline shrink-0" aria-hidden />
          )}
          {jdExpanded ? (
            <ChevronUp className="w-5 h-5 text-outline shrink-0" />
          ) : (
            <ChevronDown className="w-5 h-5 text-outline shrink-0" />
          )}
        </button>
        {jdExpanded && (
          <div className="px-4 pb-4 pt-0 w-full">
            <JDInput
              appId={app.application_id}
              initialJd={app.jd_text}
              initialCompanyProfile={app.company_profile}
              initialDynamicPrompt={app.dynamic_prompt}
              hasExistingVersion={hasVersion}
              onGenerateSuccess={handleGenerateSuccess}
              disabled={showLoadingOverlay}
            />
          </div>
        )}
      </div>

      <LlmUsagePanel
        applicationId={app.application_id}
        refreshKey={latestVersion?.version_id ?? "none"}
      />

      {hasVersion && (
        <nav
          className="flex flex-wrap items-end gap-2 border-b border-outline-variant/20 -mb-px"
          aria-label="Application sections"
        >
          <NavLink
            to={base}
            end
            className={({ isActive }) =>
              cn(
                "px-4 py-2.5 text-sm font-semibold rounded-t-xl border-b-2 -mb-px transition-colors",
                isActive
                  ? "border-primary text-primary bg-surface-container-low/80"
                  : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low/40"
              )
            }
          >
            Resume Analysis
          </NavLink>
          <NavLink
            to={`${base}/hr-review`}
            className={({ isActive }) =>
              cn(
                "shrink-0 px-4 py-2.5 text-sm font-semibold rounded-t-xl border-b-2 -mb-px transition-colors inline-flex items-center gap-1.5",
                isActive
                  ? "border-primary text-primary bg-surface-container-low/80"
                  : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low/40"
              )
            }
          >
            {hrTabPending ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin text-primary shrink-0" aria-hidden />
                <span>HR fit…</span>
              </>
            ) : versionForHr?.hr_report != null ? (
              <>HR fit ({hrScoreLabel})</>
            ) : (
              <>
                <span className="text-primary">✦</span>
                HR fit
              </>
            )}
          </NavLink>
          <NavLink
            to={`${base}/preview`}
            className={({ isActive }) =>
              cn(
                "shrink-0 px-4 py-2.5 text-sm font-semibold rounded-t-xl border-b-2 -mb-px transition-colors inline-flex items-center gap-1.5",
                isActive
                  ? "border-primary text-primary bg-surface-container-low/80"
                  : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low/40"
              )
            }
            title="Print-friendly preview; use Print → Save as PDF"
          >
            <FileText className="w-4 h-4 shrink-0" aria-hidden />
            Preview PDF
          </NavLink>
          {versionForHr?.hr_report != null ? (
            <NavLink
              to={`${base}/qa`}
              className={({ isActive }) =>
                cn(
                  "shrink-0 px-4 py-2.5 text-sm font-semibold rounded-t-xl border-b-2 -mb-px transition-colors",
                  isActive
                    ? "border-primary text-primary bg-surface-container-low/80"
                    : "border-transparent text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low/40"
                )
              }
            >
              Q&A
            </NavLink>
          ) : (
            <span
              className="shrink-0 px-4 py-2.5 text-sm font-semibold rounded-t-xl border-b-2 -mb-px border-transparent text-on-surface-variant/50 cursor-not-allowed"
              title="Complete HR Review first"
            >
              Q&A
            </span>
          )}
        </nav>
      )}

      <Outlet context={outletContext} />
    </div>
  );
}
