import { useState } from "react";
import { ArrowRight, ChevronDown, ChevronUp, CheckCircle2, Scale } from "lucide-react";
import { useApplication, useUpdateApplication } from "@/hooks/useApplications";
import type { BaselineComparisonSnapshot } from "@/types";
import { cn } from "@/utils/cn";

interface Props {
  appId: string;
}

function isCompleteSnapshot(s: unknown): s is BaselineComparisonSnapshot {
  if (!s || typeof s !== "object") return false;
  const o = s as Partial<BaselineComparisonSnapshot>;
  const kind = o.verdict?.verdict;
  if (kind !== "use_tailored" && kind !== "use_baseline" && kind !== "close_call") return false;
  const b = o.baseline;
  const t = o.tailored;
  if (!b?.ats_result || !t?.ats_result) return false;
  if (!b.resume_analysis || !t.resume_analysis) return false;
  if (typeof b.resume_analysis.word_count !== "number") return false;
  if (!o.delta || typeof o.delta.ats_score_diff !== "number") return false;
  if (!o.delta.jd_requirements || typeof o.delta.jd_requirements.total !== "number") return false;
  if (!Array.isArray(o.verdict?.reasons)) return false;
  if (!Array.isArray(o.delta.shared_keywords)) return false;
  return true;
}

function keywordTotal(ats: { matched_keywords: string[]; missing_keywords: string[] }) {
  return ats.matched_keywords.length + ats.missing_keywords.length;
}

export default function BaselineComparisonBanner({ appId }: Props) {
  const { data: app } = useApplication(appId);
  const updateApp = useUpdateApplication();
  const [expanded, setExpanded] = useState(true);

  const snapshotRaw = app?.baseline_comparison_snapshot ?? null;
  const selectedSource = app?.selected_resume_source ?? null;

  if (!isCompleteSnapshot(snapshotRaw)) return null;

  const { baseline, tailored, delta, verdict } = snapshotRaw;
  const hasSelected = selectedSource != null;
  const jd = delta.jd_requirements;

  const handleSelect = (source: "tailored" | "baseline") => {
    void updateApp.mutateAsync({
      id: appId,
      data: { selected_resume_source: source },
    });
  };

  if (!expanded) {
    return (
      <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/50 px-4 py-2.5 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-sm">
          {hasSelected ? (
            <>
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              <span className="text-on-surface font-medium">
                Using: {selectedSource === "tailored" ? "Tailored resume" : "Baseline resume"}
              </span>
              <span className="text-on-surface-variant">
                {snapshotRaw.suitability
                  ? `(Tailored ${Math.round(snapshotRaw.suitability.tailored_score)} · Baseline ${Math.round(snapshotRaw.suitability.baseline_score)} suitability)`
                  : `(Tailored ATS ${tailored.ats_result.score}% · Baseline ATS ${baseline.ats_result.score}%)`}
              </span>
            </>
          ) : (
            <>
              {verdict.verdict === "use_tailored" ? (
                <ArrowRight className="w-4 h-4 text-emerald-600 shrink-0" />
              ) : verdict.verdict === "use_baseline" ? (
                <CheckCircle2 className="w-4 h-4 text-blue-600 shrink-0" />
              ) : (
                <Scale className="w-4 h-4 text-amber-600 shrink-0" />
              )}
              <span className="text-on-surface font-medium">Resume comparison</span>
              <span className="text-on-surface-variant truncate max-w-[12rem] sm:max-w-md" title={verdict.summary}>
                {verdict.summary}
              </span>
            </>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {hasSelected && (
            <button
              type="button"
              onClick={() => handleSelect(selectedSource === "tailored" ? "baseline" : "tailored")}
              className="text-xs font-medium text-primary hover:underline"
            >
              Change
            </button>
          )}
          <button
            type="button"
            onClick={() => setExpanded(true)}
            className="text-xs font-medium text-on-surface-variant hover:text-on-surface flex items-center gap-1"
            title="Expand"
          >
            <ChevronDown className="w-3.5 h-3.5" />
            Expand
          </button>
        </div>
      </div>
    );
  }

  const verdictIcon =
    verdict.verdict === "use_tailored" ? (
      <ArrowRight className="w-5 h-5 text-emerald-600" />
    ) : verdict.verdict === "use_baseline" ? (
      <CheckCircle2 className="w-5 h-5 text-blue-600" />
    ) : (
      <Scale className="w-5 h-5 text-amber-600" />
    );

  const verdictColor =
    verdict.verdict === "use_tailored"
      ? "border-emerald-200 bg-emerald-50"
      : verdict.verdict === "use_baseline"
        ? "border-blue-200 bg-blue-50"
        : "border-amber-200 bg-amber-50";

  return (
    <div className="rounded-2xl border border-outline-variant/20 bg-white shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-outline-variant/15 bg-surface-container-low/40 flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold text-on-surface">Resume comparison</h2>
          <p className="text-[11px] text-on-surface-variant mt-0.5">
            {snapshotRaw.suitability
              ? "Hiring-manager suitability assessment plus ATS keyword details below."
              : "ATS keyword match and JD requirement coverage. For hiring-manager assessment, run HR fit from that tab."}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setExpanded(false)}
          className="text-xs text-on-surface-variant hover:text-on-surface flex items-center gap-1 shrink-0"
          title="Collapse"
        >
          <ChevronUp className="w-3.5 h-3.5" />
          Collapse
        </button>
      </div>

      <div className="p-4 space-y-4">
        <div className={cn("rounded-xl border px-4 py-3 flex items-start gap-3", verdictColor)}>
          {verdictIcon}
          <div>
            <p className="font-semibold text-on-surface text-sm">{verdict.summary}</p>
            <ul className="mt-2 space-y-1">
              {verdict.reasons.map((reason, i) => (
                <li key={i} className="text-xs text-on-surface-variant flex items-start gap-1.5">
                  <span className="shrink-0 mt-0.5">•</span>
                  <span>{reason}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {snapshotRaw.length_note && (
          <p className="text-xs text-on-surface-variant bg-surface-container-low/50 rounded-lg px-3 py-2 border border-outline-variant/20">
            {snapshotRaw.length_note}
          </p>
        )}

        {snapshotRaw.suitability && snapshotRaw.suitability.dimension_comparison?.length > 0 && (
          <div className="rounded-xl border border-outline-variant/20 bg-surface-container-low/30 p-3 space-y-2">
            <p className="text-[10px] font-bold text-outline uppercase tracking-wider">Dimension comparison</p>
            <div className="space-y-2">
              {snapshotRaw.suitability.dimension_comparison.map((d, i) => (
                <div key={i} className="flex flex-wrap items-start gap-2 text-xs">
                  <span className="font-medium text-on-surface shrink-0">{d.dimension.replace(/_/g, " ")}:</span>
                  <span
                    className={cn(
                      "shrink-0 px-1.5 py-0.5 rounded text-[10px] font-semibold",
                      d.winner === "tailored" && "bg-emerald-100 text-emerald-800",
                      d.winner === "baseline" && "bg-blue-100 text-blue-800",
                      d.winner === "tie" && "bg-slate-100 text-slate-700"
                    )}
                  >
                    {d.winner}
                  </span>
                  <span className="text-on-surface-variant">{d.explanation}</span>
                </div>
              ))}
            </div>
            {(snapshotRaw.suitability.tailored_strengths?.length > 0 ||
              snapshotRaw.suitability.baseline_strengths?.length > 0) && (
              <div className="grid grid-cols-2 gap-2 pt-2 border-t border-outline-variant/20">
                <div>
                  <p className="text-[10px] font-bold text-emerald-800 mb-1">Tailored strengths</p>
                  <ul className="list-disc pl-4 space-y-0.5 text-on-surface-variant">
                    {snapshotRaw.suitability.tailored_strengths?.slice(0, 3).map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="text-[10px] font-bold text-blue-800 mb-1">Baseline strengths</p>
                  <ul className="list-disc pl-4 space-y-0.5 text-on-surface-variant">
                    {snapshotRaw.suitability.baseline_strengths?.slice(0, 3).map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        )}

        <div className="grid grid-cols-2 gap-3">
          <div
            className={cn(
              "rounded-xl border p-3 space-y-2 transition-colors",
              selectedSource === "tailored"
                ? "border-primary bg-primary/5"
                : "border-outline-variant/20 bg-surface-container-low/30"
            )}
          >
            <p className="text-[10px] font-bold text-outline uppercase tracking-wider">Tailored</p>
            <div className="flex items-baseline gap-2 flex-wrap">
              {snapshotRaw.suitability ? (
                <>
                  <span className="text-3xl font-bold text-on-surface tabular-nums">
                    {Math.round(snapshotRaw.suitability.tailored_score)}
                  </span>
                  <span className="text-xs text-on-surface-variant">suitability</span>
                  <span className="text-xs text-on-surface-variant/70">
                    (ATS {Math.round(tailored.ats_result.score)}%)
                  </span>
                </>
              ) : (
                <>
                  <span className="text-3xl font-bold text-on-surface tabular-nums">
                    {Math.round(tailored.ats_result.score)}
                  </span>
                  <span className="text-xs text-on-surface-variant">ATS %</span>
                </>
              )}
            </div>
            <p className="text-[10px] text-on-surface-variant">
              Keywords matched: {tailored.ats_result.matched_keywords.length} / {keywordTotal(tailored.ats_result)} ·{" "}
              {tailored.resume_analysis.word_count.toLocaleString()} words
            </p>
            <button
              type="button"
              onClick={() => handleSelect("tailored")}
              disabled={updateApp.isPending}
              className={cn(
                "w-full py-2 text-xs font-semibold rounded-lg transition-colors",
                selectedSource === "tailored"
                  ? "bg-primary text-white"
                  : "border border-primary/30 text-primary hover:bg-primary/5"
              )}
            >
              {selectedSource === "tailored" ? "✓ Selected" : "Use tailored"}
            </button>
          </div>

          <div
            className={cn(
              "rounded-xl border p-3 space-y-2 transition-colors",
              selectedSource === "baseline"
                ? "border-primary bg-primary/5"
                : "border-outline-variant/20 bg-surface-container-low/30"
            )}
          >
            <p className="text-[10px] font-bold text-outline uppercase tracking-wider">Baseline</p>
            <div className="flex items-baseline gap-2 flex-wrap">
              {snapshotRaw.suitability ? (
                <>
                  <span className="text-3xl font-bold text-on-surface tabular-nums">
                    {Math.round(snapshotRaw.suitability.baseline_score)}
                  </span>
                  <span className="text-xs text-on-surface-variant">suitability</span>
                  <span className="text-xs text-on-surface-variant/70">
                    (ATS {Math.round(baseline.ats_result.score)}%)
                  </span>
                </>
              ) : (
                <>
                  <span className="text-3xl font-bold text-on-surface tabular-nums">
                    {Math.round(baseline.ats_result.score)}
                  </span>
                  <span className="text-xs text-on-surface-variant">ATS %</span>
                </>
              )}
            </div>
            <p className="text-[10px] text-on-surface-variant">
              Keywords matched: {baseline.ats_result.matched_keywords.length} / {keywordTotal(baseline.ats_result)} ·{" "}
              {baseline.resume_analysis.word_count.toLocaleString()} words
            </p>
            <button
              type="button"
              onClick={() => handleSelect("baseline")}
              disabled={updateApp.isPending}
              className={cn(
                "w-full py-2 text-xs font-semibold rounded-lg transition-colors",
                selectedSource === "baseline"
                  ? "bg-primary text-white"
                  : "border border-primary/30 text-primary hover:bg-primary/5"
              )}
            >
              {selectedSource === "baseline" ? "✓ Selected" : "Use baseline"}
            </button>
          </div>
        </div>

        <details className="group">
          <summary className="cursor-pointer text-xs font-medium text-on-surface-variant hover:text-on-surface">
            {snapshotRaw.suitability ? "Technical details (ATS)" : "Detailed comparison"}
          </summary>
          <div className="mt-3 space-y-4 text-xs">
            <div>
              <p className="font-semibold text-on-surface mb-2">Resume size</p>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-outline-variant/20 p-2 bg-surface-container-low/50">
                  <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">Tailored</p>
                  <p className="text-on-surface tabular-nums">
                    {tailored.resume_analysis.word_count.toLocaleString()} words ·{" "}
                    {tailored.resume_analysis.char_count.toLocaleString()} chars · {tailored.resume_analysis.line_count}{" "}
                    lines
                  </p>
                </div>
                <div className="rounded-lg border border-outline-variant/20 p-2 bg-surface-container-low/50">
                  <p className="text-[10px] font-bold text-outline uppercase tracking-wider mb-1">Baseline</p>
                  <p className="text-on-surface tabular-nums">
                    {baseline.resume_analysis.word_count.toLocaleString()} words ·{" "}
                    {baseline.resume_analysis.char_count.toLocaleString()} chars · {baseline.resume_analysis.line_count}{" "}
                    lines
                  </p>
                </div>
              </div>
            </div>

            {jd.total > 0 && (
              <div>
                <p className="font-semibold text-on-surface mb-2">Structured JD requirements (from generation)</p>
                <p className="text-on-surface-variant mb-2">
                  Heuristic: whether key phrases from each extracted requirement appear in the resume text. Baseline:{" "}
                  {jd.met_baseline_count}/{jd.total} · Tailored: {jd.met_tailored_count}/{jd.total}
                </p>
                {jd.only_tailored.length > 0 && (
                  <div className="mb-2">
                    <p className="text-emerald-700 font-medium mb-1">Stronger in tailored only ({jd.only_tailored.length})</p>
                    <ul className="list-disc pl-4 space-y-0.5 text-on-surface-variant max-h-28 overflow-y-auto">
                      {jd.only_tailored.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {jd.only_baseline.length > 0 && (
                  <div className="mb-2">
                    <p className="text-blue-800 font-medium mb-1">Stronger in baseline only ({jd.only_baseline.length})</p>
                    <ul className="list-disc pl-4 space-y-0.5 text-on-surface-variant max-h-28 overflow-y-auto">
                      {jd.only_baseline.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {jd.neither.length > 0 && (
                  <div>
                    <p className="text-amber-800 font-medium mb-1">Weak in both ({jd.neither.length})</p>
                    <ul className="list-disc pl-4 space-y-0.5 text-on-surface-variant max-h-24 overflow-y-auto">
                      {jd.neither.slice(0, 12).map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                      {jd.neither.length > 12 ? (
                        <li className="text-on-surface-variant/80">…and {jd.neither.length - 12} more</li>
                      ) : null}
                    </ul>
                  </div>
                )}
              </div>
            )}

            <div>
              <p className="font-semibold text-on-surface mb-2">ATS score diff</p>
              <p
                className={cn(
                  "tabular-nums font-bold",
                  delta.ats_score_diff > 0
                    ? "text-emerald-600"
                    : delta.ats_score_diff < 0
                      ? "text-rose-600"
                      : "text-on-surface-variant"
                )}
              >
                {delta.ats_score_diff > 0 ? "+" : ""}
                {delta.ats_score_diff} points (tailored minus baseline)
              </p>
            </div>

            <div>
              <p className="font-semibold text-on-surface mb-1">Shared JD keywords ({delta.shared_keywords.length})</p>
              <div className="flex flex-wrap gap-1 max-h-24 overflow-y-auto">
                {delta.shared_keywords.map((k) => (
                  <span key={k} className="px-1.5 py-0.5 bg-slate-100 text-slate-800 text-[10px] rounded">
                    {k}
                  </span>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <p className="font-semibold text-emerald-800 mb-1">New in tailored ({delta.new_keywords_matched.length})</p>
                <div className="flex flex-wrap gap-1 max-h-32 overflow-y-auto">
                  {delta.new_keywords_matched.map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-emerald-50 text-emerald-800 text-[10px] rounded">
                      {k}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-semibold text-rose-800 mb-1">Only in baseline ({delta.lost_keywords.length})</p>
                <div className="flex flex-wrap gap-1 max-h-32 overflow-y-auto">
                  {delta.lost_keywords.map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-rose-50 text-rose-800 text-[10px] rounded">
                      {k}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <p className="font-semibold text-on-surface mb-1">
                  Missing vs JD pool — tailored ({tailored.ats_result.missing_keywords.length})
                </p>
                <div className="flex flex-wrap gap-1 max-h-36 overflow-y-auto border border-outline-variant/15 rounded-lg p-2 bg-surface-container-low/30">
                  {tailored.ats_result.missing_keywords.map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-amber-50 text-amber-900 text-[10px] rounded">
                      {k}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <p className="font-semibold text-on-surface mb-1">
                  Missing vs JD pool — baseline ({baseline.ats_result.missing_keywords.length})
                </p>
                <div className="flex flex-wrap gap-1 max-h-36 overflow-y-auto border border-outline-variant/15 rounded-lg p-2 bg-surface-container-low/30">
                  {baseline.ats_result.missing_keywords.map((k) => (
                    <span key={k} className="px-1.5 py-0.5 bg-amber-50 text-amber-900 text-[10px] rounded">
                      {k}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </details>
      </div>
    </div>
  );
}
