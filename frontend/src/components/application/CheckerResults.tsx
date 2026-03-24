import { useCheck, useDismissCheckerFlag } from "@/hooks/useApplications";
import { useApplicationVersion } from "@/hooks/useApplications";
import type { CheckerResponse, CheckerResultsStored } from "@/types";

interface Props {
  appId: string;
  versionId: string | null;
}

function truncate(s: string, max = 60) {
  if (s.length <= max) return s;
  return s.slice(0, max).trim() + "…";
}

function CheckerResultsInner({
  results,
  bulletsById,
  dismissedIds,
  isPending,
  onRun,
  onDismiss,
  dismissPending,
}: {
  results: CheckerResultsStored | CheckerResponse;
  bulletsById: Map<string, { company: string; title: string; text: string }>;
  dismissedIds: Set<string>;
  isPending: boolean;
  onRun: () => void;
  onDismiss: (selectedBulletId: string) => void;
  dismissPending: boolean;
}) {
  const llmResults = results.llm_results ?? [];
  const combinedFlags = "combined_flags" in results ? results.combined_flags ?? [] : [];
  const representationFlags =
    "representation_flags" in results && Array.isArray(results.representation_flags)
      ? results.representation_flags
      : [];
  const overallPass = "overall_pass" in results ? results.overall_pass : true;
  const actionRequired = combinedFlags.filter(
    (f) => f.action_required && !dismissedIds.has(f.selected_bullet_id)
  );

  return (
    <div className="space-y-4">
      <div className="p-3 rounded-lg bg-surface-container/80 border border-outline-variant/20 text-xs text-on-surface-variant space-y-2">
        <p className="font-medium text-on-surface">What does this check do?</p>
        <p>
          <strong>Factual accuracy:</strong> Each bullet is compared to your original verified source. 
          <strong> Pass</strong> = content matches. <strong>Fail</strong> = numbers, claims, or entities may have changed.
        </p>
        <p>
          <strong>Entailment (NLI — Natural Language Inference):</strong> Measures how well the rewritten text preserves the original meaning. 
          Low scores may show &quot;Likely drift — action required&quot; even when factual check passes.
        </p>
      </div>

      <button
        onClick={onRun}
        disabled={isPending}
        className="w-full py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold disabled:opacity-50"
      >
        {isPending ? "Running..." : "Run Checker"}
      </button>

      {/* Overall status */}
      <div
        className={`p-3 rounded-lg text-sm font-medium ${
          overallPass
            ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
            : "bg-rose-50 text-rose-800 border border-rose-200"
        }`}
      >
        {overallPass ? (
          "All checks passed — Your resume bullets are faithful to the source."
        ) : (() => {
          const highCount = actionRequired.filter((f) => f.severity === "high").length;
          const medCount = actionRequired.filter((f) => f.severity === "medium").length;
          const lowCount = actionRequired.filter((f) => f.severity === "low").length;
          return (
            <span>
              {actionRequired.length} issue{actionRequired.length !== 1 ? "s" : ""} found
              {highCount > 0 && <span className="ml-1.5 inline-block px-1.5 py-0.5 text-[10px] rounded bg-rose-200 text-rose-900">{highCount} high</span>}
              {medCount > 0 && <span className="ml-1 inline-block px-1.5 py-0.5 text-[10px] rounded bg-amber-200 text-amber-900">{medCount} medium</span>}
              {lowCount > 0 && <span className="ml-1 inline-block px-1.5 py-0.5 text-[10px] rounded bg-slate-200 text-slate-700">{lowCount} low</span>}
              <span className="block mt-1 text-xs font-normal">High-severity items are potential hallucinations — review these first.</span>
            </span>
          );
        })()}
      </div>

      {representationFlags.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider">
            Representation
          </h4>
          <p className="text-[11px] text-on-surface-variant">
            Heuristic checks vs your full bullet bank (not LLM).
          </p>
          {representationFlags.map((f, i) => (
            <div
              key={i}
              className="p-3 rounded-lg border border-amber-200/80 bg-amber-50/50 text-sm"
            >
              <span className="text-[10px] font-bold uppercase text-amber-900">{f.type}</span>
              <span className="ml-2 text-[10px] text-amber-800">({f.severity})</span>
              <p className="mt-1 text-xs text-amber-950">{f.description}</p>
            </div>
          ))}
        </div>
      )}

      {/* Bullet-by-bullet results */}
      <div className="space-y-2">
        <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider">
          Per-bullet results
        </h4>
        {llmResults.map((r) => {
          const meta = bulletsById.get(r.selected_bullet_id);
          const flag = combinedFlags.find((f) => f.selected_bullet_id === r.selected_bullet_id);
          const isDismissed = dismissedIds.has(r.selected_bullet_id);
          const hasIssue = !isDismissed && (r.status === "fail" || (flag?.action_required ?? false));
          const displayReason = flag?.flag_reason ?? r.flag_reason ?? r.reasoning;

          return (
            <div
              key={r.selected_bullet_id}
              className={`p-3 rounded-lg border text-sm min-w-0 overflow-hidden ${
                hasIssue
                  ? "bg-rose-50/80 border-rose-200"
                  : "bg-emerald-50/80 border-emerald-200"
              }`}
            >
              <div className="flex items-start justify-between gap-2 min-w-0">
                <div className="flex items-center gap-1.5 shrink-0">
                  <span className="font-bold uppercase text-[10px]">
                    {hasIssue ? "Review" : "Pass"}
                  </span>
                  {hasIssue && (flag?.severity ?? r.severity) && (
                    <span
                      className={`text-[9px] font-semibold px-1.5 py-0.5 rounded uppercase ${
                        (flag?.severity ?? r.severity) === "high"
                          ? "bg-rose-100 text-rose-800"
                          : (flag?.severity ?? r.severity) === "medium"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {flag?.severity ?? r.severity ?? ""}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 min-w-0 flex-1 justify-end">
                  {meta && (
                    <span className="text-[10px] text-outline truncate min-w-0">
                      {meta.company} — {meta.title}
                    </span>
                  )}
                  {hasIssue && (
                    <button
                      type="button"
                      onClick={() => onDismiss(r.selected_bullet_id)}
                      disabled={dismissPending}
                      className="text-[10px] font-medium text-rose-700 hover:underline disabled:opacity-50 shrink-0"
                    >
                      Dismiss
                    </button>
                  )}
                </div>
              </div>
              {meta && (
                <p className="mt-1 text-on-surface-variant text-xs">
                  &quot;{truncate(meta.text, 80)}&quot;
                </p>
              )}
              {displayReason && (
                <p className="mt-2 text-xs">{displayReason}</p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function CheckerResults({ appId, versionId }: Props) {
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const check = useCheck(appId, versionId ?? "");
  const dismissFlag = useDismissCheckerFlag(appId, versionId ?? "");

  // Prefer persisted results from version (survives tab switch), then mutation result
  const results = version?.checker_results ?? check.data ?? null;

  const bulletsById = new Map<string, { company: string; title: string; text: string }>();
  if (version?.selected_bullets) {
    for (const b of version.selected_bullets) {
      bulletsById.set(b.selected_bullet_id, {
        company: b.role_company,
        title: b.role_title,
        text: b.rewritten_text,
      });
    }
  }

  if (!versionId) {
    return (
      <p className="text-sm text-on-surface-variant">Generate a resume first.</p>
    );
  }

  if (!results) {
    return (
      <div className="space-y-4">
        <div className="p-3 rounded-lg bg-surface-container/80 border border-outline-variant/20 text-xs text-on-surface-variant space-y-2">
          <p className="font-medium text-on-surface">What does this check do?</p>
          <p>
            <strong>Factual accuracy:</strong> Each bullet is compared to your original verified source. 
            <strong> Pass</strong> = content matches. <strong>Fail</strong> = numbers, claims, or entities may have changed.
          </p>
          <p>
            <strong>Entailment (NLI — Natural Language Inference):</strong> Measures how well the rewritten text preserves the original meaning. 
            Low scores may show &quot;Likely drift — action required&quot; even when factual check passes.
          </p>
        </div>
        <button
          onClick={() => check.mutate()}
          disabled={check.isPending}
          className="w-full py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold disabled:opacity-50"
        >
          {check.isPending ? "Running..." : "Run Checker"}
        </button>
      </div>
    );
  }

  const dismissedIds = new Set(
    (version?.selected_bullets ?? [])
      .filter((b) => b.checker_status === "dismissed")
      .map((b) => b.selected_bullet_id)
  );

  return (
    <CheckerResultsInner
      results={results}
      bulletsById={bulletsById}
      dismissedIds={dismissedIds}
      isPending={check.isPending}
      onRun={() => check.mutate()}
      onDismiss={(id) => dismissFlag.mutate(id)}
      dismissPending={dismissFlag.isPending}
    />
  );
}
