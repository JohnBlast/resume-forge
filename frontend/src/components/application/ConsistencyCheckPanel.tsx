import { useConsistencyCheck } from "@/hooks/useApplications";

interface Props {
  appId: string;
  versionId: string | null;
}

interface Divergence {
  slot_index: number;
  role_company: string;
  role_title: string;
  divergence_type: string;
  original_rewritten_text: string | null;
  new_rewritten_text: string | null;
  message: string;
}

interface ConsistencyResult {
  baseline_version_id: string;
  new_version_id: string;
  divergences: Divergence[];
  divergence_count: number;
}

export default function ConsistencyCheckPanel({ appId, versionId }: Props) {
  const check = useConsistencyCheck(appId, versionId ?? "");
  const raw = check.data;
  const result: ConsistencyResult | null = raw
    ? {
        baseline_version_id: raw.baseline_version_id,
        new_version_id: raw.new_version_id,
        divergences: (raw.divergences ?? []) as Divergence[],
        divergence_count: (raw.divergences ?? []).length,
      }
    : null;

  if (!versionId) {
    return (
      <p className="text-sm text-on-surface-variant">Generate recommendations first.</p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="p-3 rounded-lg bg-amber-50/80 border border-amber-200 text-xs text-amber-900">
        <p className="font-medium">Lightweight audit</p>
        <p className="mt-0.5">
          Audits your selected bullets against the JD for drift and fit. Does not regenerate.
          Use for high-stakes applications. ~$0.01–0.02 per run.
        </p>
      </div>

      <button
        onClick={() => check.mutate()}
        disabled={check.isPending}
        className="w-full py-2.5 bg-gradient-to-br from-amber-500 to-amber-600 text-white rounded-xl font-semibold disabled:opacity-50"
      >
        {check.isPending ? "Running..." : "Run Consistency Check"}
      </button>

      {result && (
        <div className="space-y-4">
          <div
            className={`p-3 rounded-lg text-sm font-medium ${
              result.divergence_count === 0
                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                : "bg-amber-50 text-amber-800 border border-amber-200"
            }`}
          >
            {result.divergence_count === 0 ? (
              "No divergences — Generation is consistent."
            ) : (
              <span>
                {result.divergence_count} divergence{result.divergence_count !== 1 ? "s" : ""} found. 
                Review below.
              </span>
            )}
          </div>

          {result.divergences.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-[10px] font-bold text-outline uppercase tracking-wider">
                Divergent bullets
              </h4>
              {result.divergences.map((d, i) => (
                <div
                  key={i}
                  className="p-3 rounded-lg border border-amber-200 bg-amber-50/50 text-sm"
                >
                  <div className="text-[10px] text-outline mb-1">
                    {d.role_company} · {d.role_title} (slot {d.slot_index})
                  </div>
                  <p className="text-xs text-amber-800 mb-2">{d.message}</p>
                  {d.original_rewritten_text && (
                    <div className="mb-2">
                      <span className="text-[10px] font-bold text-outline">Original: </span>
                      <p className="text-on-surface-variant text-xs mt-0.5">
                        {d.original_rewritten_text}
                      </p>
                    </div>
                  )}
                  {d.new_rewritten_text && (
                    <div>
                      <span className="text-[10px] font-bold text-outline">New: </span>
                      <p className="text-on-surface-variant text-xs mt-0.5">
                        {d.new_rewritten_text}
                      </p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
