import { useEffect, useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";
import {
  useApplication,
  useApplicationVersion,
  useBaselineComparisonEnabled,
  useReview,
  useReviewBaseline,
} from "@/hooks/useApplications";
import type { HRReportStored } from "@/types";
import { formatOverallRecommendationLabel } from "./hrReviewDisplay";
import { cn } from "@/utils/cn";

interface Props {
  appId: string;
  versionId: string | null;
}

export default function HRReviewDashboard({ appId, versionId }: Props) {
  const { data: app } = useApplication(appId);
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { showBaselineUi } = useBaselineComparisonEnabled(appId);
  const review = useReview(appId, versionId ?? "");
  const baselineReview = useReviewBaseline(appId, versionId ?? "");
  const [reviewSource, setReviewSource] = useState<"tailored" | "baseline">(
    app?.selected_resume_source === "baseline" ? "baseline" : "tailored"
  );
  const [scoresCompact, setScoresCompact] = useState(false);

  useEffect(() => {
    if (!showBaselineUi) {
      setReviewSource("tailored");
    } else if (app?.selected_resume_source === "baseline" || app?.selected_resume_source === "tailored") {
      setReviewSource(app.selected_resume_source);
    }
  }, [showBaselineUi, app?.selected_resume_source]);

  const tailoredHrReport: HRReportStored | null = version?.hr_report ?? review.data ?? null;
  const baselineHrReport: HRReportStored | null = app?.baseline_hr_report ?? baselineReview.data ?? null;

  const hrReport: HRReportStored | null =
    showBaselineUi && reviewSource === "baseline" ? baselineHrReport : tailoredHrReport;
  const hasReport = hrReport != null;

  const anyReviewPending = review.isPending || baselineReview.isPending;
  const isPending =
    showBaselineUi && reviewSource === "baseline" ? baselineReview.isPending : review.isPending;

  const runActiveReview = () => {
    if (showBaselineUi && reviewSource === "baseline") baselineReview.mutate();
    else review.mutate();
  };

  if (!versionId) {
    return (
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 p-6 text-sm text-on-surface-variant">
        Generate recommendations first, then you can run an HR review from this page.
      </div>
    );
  }

  const categoryEntries =
    hasReport && hrReport.category_scores ? Object.entries(hrReport.category_scores) : [];

  const compactScoresSummary =
    hasReport && hrReport
      ? [
          `Overall Score: ${Math.round(hrReport.overall_score)}`,
          ...categoryEntries.map(([cat, score]) => `${cat.replace(/_/g, " ")}: ${score}`),
        ].join(" - ")
      : "";

  const showExpandedBody = !hasReport || !scoresCompact;

  const bothReports = tailoredHrReport && baselineHrReport;

  return (
    <div className="rounded-2xl border border-outline-variant/20 bg-white shadow-sm overflow-hidden">
      <div className="px-3 py-2.5 md:px-5 md:py-3 border-b border-outline-variant/15 bg-surface-container-low/40">
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
          <div className="min-w-0 flex-1 space-y-1">
            <h2 className="text-sm font-bold text-on-surface md:text-base leading-tight">
              HR fit overview
            </h2>
            {showBaselineUi ? (
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setReviewSource("tailored")}
                  className={cn(
                    "px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors",
                    reviewSource === "tailored"
                      ? "bg-primary text-white border-primary"
                      : "border-outline-variant/35 text-on-surface-variant hover:bg-surface-container-low/80"
                  )}
                >
                  Tailored resume
                </button>
                <button
                  type="button"
                  onClick={() => setReviewSource("baseline")}
                  className={cn(
                    "px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors",
                    reviewSource === "baseline"
                      ? "bg-primary text-white border-primary"
                      : "border-outline-variant/35 text-on-surface-variant hover:bg-surface-container-low/80"
                  )}
                >
                  Baseline resume
                </button>
              </div>
            ) : null}
            {hasReport && scoresCompact ? (
              <p className="text-[11px] sm:text-xs text-on-surface-variant leading-snug font-normal">
                {compactScoresSummary}
              </p>
            ) : null}
          </div>

          {hasReport ? (
            <button
              type="button"
              onClick={() => setScoresCompact((c) => !c)}
              className="shrink-0 inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-semibold border border-outline-variant/30 text-on-surface-variant hover:bg-surface-container-low/80 hover:text-on-surface self-start mt-0.5"
              aria-expanded={!scoresCompact}
            >
              {scoresCompact ? (
                <>
                  <ChevronDown className="w-3.5 h-3.5 shrink-0" aria-hidden />
                  <span className="whitespace-nowrap">Expand</span>
                </>
              ) : (
                <>
                  <ChevronUp className="w-3.5 h-3.5 shrink-0" aria-hidden />
                  <span className="whitespace-nowrap">Collapse</span>
                </>
              )}
            </button>
          ) : null}
        </div>
      </div>

      {showExpandedBody ? (
        <div className="p-3 md:p-4 space-y-4">
          {bothReports ? (
            <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/40 px-3 py-2.5 text-[11px] text-on-surface space-y-1">
              <p className="font-semibold text-on-surface text-xs">Comparison</p>
              <p>
                <span className="text-on-surface-variant">Tailored: </span>
                <span className="font-bold tabular-nums">{Math.round(tailoredHrReport.overall_score)}</span>
                <span className="mx-1.5 text-on-surface-variant">·</span>
                {formatOverallRecommendationLabel(tailoredHrReport.overall_recommendation)}
              </p>
              <p>
                <span className="text-on-surface-variant">Baseline: </span>
                <span className="font-bold tabular-nums">{Math.round(baselineHrReport.overall_score)}</span>
                <span className="mx-1.5 text-on-surface-variant">·</span>
                {formatOverallRecommendationLabel(baselineHrReport.overall_recommendation)}
              </p>
            </div>
          ) : null}

          {hasReport ? (
            <>
              <div className="flex flex-col lg:flex-row lg:items-stretch gap-4 lg:gap-6">
                <div className="w-full lg:w-[35%] shrink-0 rounded-xl border border-outline-variant/20 bg-surface-container-low/50 p-3 md:p-4 min-w-0">
                  <p className="text-[8px] font-bold text-outline uppercase tracking-wider mb-3">
                    Fit scores
                  </p>
                  <div className="flex flex-col sm:flex-row sm:items-stretch gap-4 sm:gap-4">
                    <div className="shrink-0 sm:min-w-[6rem]">
                      <p className="text-[8px] font-bold text-outline uppercase tracking-wider mb-0.5">
                        Overall
                      </p>
                      <p className="text-4xl sm:text-5xl lg:text-6xl font-bold text-on-surface tabular-nums leading-none tracking-tight">
                        {Math.round(hrReport.overall_score)}
                      </p>
                      <p className="text-[9px] text-on-surface-variant mt-1">Scale 0–100</p>
                    </div>
                    {categoryEntries.length > 0 ? (
                      <>
                        <div
                          className="hidden sm:block w-px bg-outline-variant/25 shrink-0 self-stretch min-h-[4rem]"
                          aria-hidden
                        />
                        <div className="min-w-0 flex-1 sm:pt-0 pt-3 border-t border-outline-variant/20 sm:border-t-0">
                          <div className="grid grid-cols-2 gap-x-5 gap-y-3 sm:px-1">
                            {categoryEntries.map(([cat, score]) => (
                              <div key={cat} className="min-w-0">
                                <p
                                  className="text-[8px] text-on-surface-variant truncate leading-tight"
                                  title={cat.replace(/_/g, " ")}
                                >
                                  {cat.replace(/_/g, " ")}
                                </p>
                                <p className="text-xl sm:text-2xl font-bold text-on-surface tabular-nums leading-none mt-0.5">
                                  {score}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      </>
                    ) : null}
                  </div>
                </div>

                <div className="w-full lg:w-[65%] min-w-0 space-y-2 lg:border-l lg:border-outline-variant/20 lg:pl-6">
                  <div>
                    <p className="text-[8px] font-bold text-outline uppercase tracking-wider mb-1">
                      General recommendation
                    </p>
                    <span
                      className={`inline-block px-2 py-1 rounded-md text-xs font-medium ${
                        hrReport.overall_recommendation === "apply_as_is"
                          ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                          : hrReport.overall_recommendation === "apply_with_revisions"
                            ? "bg-amber-50 text-amber-800 border border-amber-200"
                            : "bg-rose-50 text-rose-800 border border-rose-200"
                      }`}
                    >
                      {formatOverallRecommendationLabel(hrReport.overall_recommendation)}
                    </span>
                  </div>
                  {hrReport.recommendation_rationale ? (
                    <p className="text-sm text-on-surface leading-relaxed max-w-none">
                      {hrReport.recommendation_rationale}
                    </p>
                  ) : null}
                </div>
              </div>
              <p className="text-[11px] text-on-surface-variant border-t border-outline-variant/15 pt-3">
                Changed your resume a lot?{" "}
                <span className="font-medium text-on-surface">Re-do HR review</span> to refresh the score
                and lists below.
              </p>
            </>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-12 gap-3 md:gap-4 items-center">
              <div className="md:col-span-3 flex flex-col items-start">
                <p className="text-[8px] font-bold text-outline uppercase tracking-wider mb-0.5">
                  Overall score
                </p>
                <p className="text-4xl font-bold text-outline/40 leading-none">—</p>
                <p className="text-[10px] text-on-surface-variant mt-1">Run review to get a score</p>
              </div>
              <div className="md:col-span-9 p-2.5 rounded-lg bg-primary/5 border border-primary/15 text-[11px] text-on-surface-variant space-y-1">
                <p className="font-semibold text-on-surface text-xs">Start here</p>
                <p>
                  {showBaselineUi && reviewSource === "baseline" ? (
                    <>
                      Run an HR-style review of your baseline resume (from Settings → Profile) against this
                      job description.
                    </>
                  ) : (
                    <>
                      Run an HR-style review of your tailored recommendations against the job description.
                      You&apos;ll see a fit score, a clear verdict, and structured issues and actions below.
                    </>
                  )}
                </p>
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={() => runActiveReview()}
            disabled={anyReviewPending}
            className="w-full py-2.5 text-sm bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-md hover:opacity-95 disabled:opacity-50"
          >
            {isPending
              ? "Running…"
              : hasReport
                ? "Re-do HR review"
                : showBaselineUi && reviewSource === "baseline"
                  ? "Start baseline HR review"
                  : "Start HR review"}
          </button>
        </div>
      ) : null}
    </div>
  );
}
