import { useEffect, useState } from "react";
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

function formatResumeStatus(status: string): string {
  const map: Record<string, string> = {
    fully_addressed: "Fully addressed — Resume clearly demonstrates this requirement",
    partially_addressed: "Partially addressed — Present but could be stronger; add concrete evidence or clearer alignment",
    not_addressed: "Not addressed — Resume does not yet demonstrate this requirement; consider adding relevant experience",
  };
  return map[status] ?? status.replace(/_/g, " ");
}

export default function HRReport({ appId, versionId }: Props) {
  const { data: app } = useApplication(appId);
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { showBaselineUi } = useBaselineComparisonEnabled(appId);
  const review = useReview(appId, versionId ?? "");
  const baselineReview = useReviewBaseline(appId, versionId ?? "");
  const [reviewSource, setReviewSource] = useState<"tailored" | "baseline">("tailored");

  useEffect(() => {
    if (!showBaselineUi) setReviewSource("tailored");
  }, [showBaselineUi]);

  const tailoredHrReport: HRReportStored | null = version?.hr_report ?? review.data ?? null;
  const baselineHrReport: HRReportStored | null = app?.baseline_hr_report ?? baselineReview.data ?? null;
  const hrReport: HRReportStored | null =
    showBaselineUi && reviewSource === "baseline" ? baselineHrReport : tailoredHrReport;

  const anyReviewPending = review.isPending || baselineReview.isPending;
  const isPending =
    showBaselineUi && reviewSource === "baseline" ? baselineReview.isPending : review.isPending;

  const runActiveReview = () => {
    if (showBaselineUi && reviewSource === "baseline") baselineReview.mutate();
    else review.mutate();
  };

  if (!versionId) {
    return (
      <p className="text-sm text-on-surface-variant">Generate recommendations first.</p>
    );
  }

  const bothReports = tailoredHrReport && baselineHrReport;

  return (
    <div className="space-y-4">
      <div className="p-3 rounded-lg bg-surface-container/80 border border-outline-variant/20 text-xs text-on-surface-variant space-y-2">
        <p className="font-medium text-on-surface">Start here</p>
        {showBaselineUi ? (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setReviewSource("tailored")}
              className={cn(
                "px-2 py-1 rounded-md text-[11px] font-semibold border",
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
                "px-2 py-1 rounded-md text-[11px] font-semibold border",
                reviewSource === "baseline"
                  ? "bg-primary text-white border-primary"
                  : "border-outline-variant/35 text-on-surface-variant hover:bg-surface-container-low/80"
              )}
            >
              Baseline resume
            </button>
          </div>
        ) : null}
        <p>
          {showBaselineUi && reviewSource === "baseline" ? (
            <>Review your uploaded baseline resume against the job description.</>
          ) : (
            <>
              Run an HR-style review of your recommendations against the job description. You&apos;ll get a fit
              score, gap list, and suggestions. Then use{" "}
              <span className="font-medium text-on-surface">Gaps &amp; recommendations</span> on the left to add
              bullets or mark items done.
            </>
          )}
        </p>
      </div>

      {bothReports ? (
        <div className="p-3 rounded-lg border border-outline-variant/20 bg-surface-container-low/50 text-[11px] text-on-surface space-y-1">
          <p className="font-semibold text-xs">Comparison</p>
          <p>
            Tailored: <span className="font-bold">{Math.round(tailoredHrReport.overall_score)}</span> —{" "}
            {formatOverallRecommendationLabel(tailoredHrReport.overall_recommendation)}
          </p>
          <p>
            Baseline: <span className="font-bold">{Math.round(baselineHrReport.overall_score)}</span> —{" "}
            {formatOverallRecommendationLabel(baselineHrReport.overall_recommendation)}
          </p>
        </div>
      ) : null}

      <button
        onClick={() => runActiveReview()}
        disabled={anyReviewPending}
        className="w-full py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold disabled:opacity-50"
      >
        {isPending
          ? "Running…"
          : hrReport
            ? "Re-do HR review"
            : showBaselineUi && reviewSource === "baseline"
              ? "Start baseline HR review"
              : "Start HR review"}
      </button>

      {hrReport && (
        <div className="space-y-4">
          <div className="p-3 rounded-lg bg-surface-container/80 border border-outline-variant/20">
            <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">
              Overall score
            </h4>
            <p className="text-2xl font-bold text-on-surface">{hrReport.overall_score}</p>
            <p className="text-xs text-on-surface-variant mt-0.5">0–100</p>
          </div>

          <div>
            <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
              Recommendation
            </h4>
            <span
              className={`inline-block px-3 py-1.5 rounded-lg text-sm font-medium ${
                hrReport.overall_recommendation === "apply_as_is"
                  ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                  : hrReport.overall_recommendation === "apply_with_revisions"
                  ? "bg-amber-50 text-amber-800 border border-amber-200"
                  : "bg-rose-50 text-rose-800 border border-rose-200"
              }`}
            >
              {formatOverallRecommendationLabel(hrReport.overall_recommendation)}
            </span>
            {hrReport.recommendation_rationale && (
              <p className="mt-2 text-sm text-on-surface-variant">
                {hrReport.recommendation_rationale}
              </p>
            )}
          </div>

          {hrReport.category_scores && Object.keys(hrReport.category_scores).length > 0 && (
            <div>
              <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
                Category scores
              </h4>
              <div className="space-y-1.5">
                {Object.entries(hrReport.category_scores).map(([cat, score]) => (
                  <div key={cat} className="flex justify-between items-center text-sm">
                    <span className="text-on-surface-variant">{cat.replace(/_/g, " ")}</span>
                    <span className="font-medium">{score}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {hrReport.gaps?.length > 0 && (
            <div>
              <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
                Gaps vs. job description
              </h4>
              <ul className="space-y-2">
                {[...hrReport.gaps]
                  .sort((a, b) => {
                    const order = { not_addressed: 0, partially_addressed: 1, fully_addressed: 2 };
                    const sa = a.resume_status ?? "";
                    const sb = b.resume_status ?? "";
                    return (order[sa as keyof typeof order] ?? 2) - (order[sb as keyof typeof order] ?? 2);
                  })
                  .map((g, i) => {
                    const status = g.resume_status ?? "not_addressed";
                    const isDealbreaker = !!g.dealbreaker;
                    const gapStyles = isDealbreaker
                      ? "bg-rose-100/90 border-rose-300 ring-1 ring-rose-300"
                      : status === "not_addressed"
                        ? "bg-rose-50/80 border-rose-200"
                        : status === "partially_addressed"
                        ? "bg-amber-50/80 border-amber-200"
                        : "bg-slate-50/80 border-slate-200";
                    return (
                  <li key={i} className={`p-3 rounded-lg border ${gapStyles} text-sm`}>
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium text-on-surface">{g.jd_requirement}</p>
                      {isDealbreaker && (
                        <span className="shrink-0 text-[9px] font-bold px-1.5 py-0.5 rounded bg-rose-200 text-rose-900 uppercase tracking-wide">
                          Dealbreaker
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-on-surface-variant">
                      {formatResumeStatus(g.resume_status ?? "")}
                    </p>
                    {g.detail && (
                      <p className="mt-1 text-xs text-outline">{g.detail}</p>
                    )}
                    {g.matching_bank_bullet?.bullet_text && (
                      <p className="mt-1.5 text-xs text-emerald-700 bg-emerald-50/80 rounded px-2 py-1 border border-emerald-200">
                        <span className="font-medium">Suggested bullet: </span>
                        {g.matching_bank_bullet.bullet_text}
                      </p>
                    )}
                  </li>
                    );
                  })}
              </ul>
            </div>
          )}

          {hrReport.regeneration_candidates && hrReport.regeneration_candidates.length > 0 && (
            <div className="p-3 rounded-lg bg-primary/5 border border-primary/20">
              <h4 className="text-[10px] font-bold text-primary uppercase tracking-wider mb-2">
                Regeneration candidates
              </h4>
              <p className="text-xs text-on-surface-variant mb-2">
                These unused bullets from your bank could close high-impact gaps. Consider regenerating with these included.
              </p>
              <ul className="space-y-1.5">
                {hrReport.regeneration_candidates.map((rc, i) => (
                  <li key={i} className="text-xs bg-white/80 border border-outline-variant/20 rounded px-2 py-1.5">
                    <p className="text-on-surface">{rc.bullet_text}</p>
                    <p className="mt-0.5 text-on-surface-variant">
                      Closes: {rc.closes_gap}
                      <span className={`ml-1.5 inline-block px-1 py-0.5 rounded text-[9px] font-medium ${
                        rc.impact === "high" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-800"
                      }`}>
                        {rc.impact} impact
                      </span>
                    </p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {hrReport.recommendations?.length > 0 && (
            <div>
              <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-2">
                Recommendations
              </h4>
              <ul className="space-y-2">
                {[...(hrReport.recommendations ?? [])]
                  .sort((a, b) => (a.priority ?? 999) - (b.priority ?? 999))
                  .map((r, i) => (
                  <li
                    key={i}
                    className={`p-3 rounded-lg border text-sm ${
                      r.impact === "high"
                        ? "bg-rose-50/80 border-rose-200"
                        : r.impact === "medium"
                        ? "bg-amber-50/80 border-amber-200"
                        : "bg-emerald-50/80 border-emerald-200"
                    }`}
                  >
                    <p className="font-medium text-on-surface">{r.action}</p>
                    {r.reason && (
                      <p className="mt-1 text-on-surface-variant">{r.reason}</p>
                    )}
                    <span
                      className={`inline-block mt-1.5 text-[10px] font-medium px-1.5 py-0.5 rounded ${
                        r.impact === "high"
                          ? "bg-rose-100 text-rose-800"
                          : r.impact === "medium"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {r.impact ?? "medium"} impact
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

        </div>
      )}
    </div>
  );
}
