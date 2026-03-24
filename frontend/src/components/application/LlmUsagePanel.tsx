import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Coins } from "lucide-react";
import { applicationsApi } from "@/api/applications";
import { cn } from "@/utils/cn";

const usd = new Intl.NumberFormat(undefined, {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
});

function costBasisLabel(basis: string): string {
  if (basis === "api_list_price") {
    return "API tokens × list price";
  }
  return "Estimated (no token usage)";
}

export default function LlmUsagePanel({
  applicationId,
  refreshKey,
}: {
  applicationId: string;
  /** Bump when versions change so totals update after LLM work. */
  refreshKey?: string | number;
}) {
  const [open, setOpen] = useState(false);

  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["llm-usage", applicationId, refreshKey],
    queryFn: () => applicationsApi.getLlmUsage(applicationId),
    enabled: !!applicationId,
    staleTime: 15_000,
    refetchOnWindowFocus: true,
  });

  const summary = data;
  const totalCalls = summary?.total_calls ?? 0;
  const totalCost = summary?.total_cost_usd ?? 0;

  return (
    <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low/50 overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between gap-3 px-4 py-3 text-left hover:bg-surface-container-low/80"
        aria-expanded={open}
      >
        <span className="flex items-center gap-2 min-w-0">
          <Coins className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" aria-hidden />
          <span className="font-medium text-on-surface truncate">LLM usage &amp; cost</span>
          {!open && !isLoading && totalCalls > 0 && (
            <span className="text-on-surface-variant text-sm font-normal tabular-nums">
              {totalCalls} call{totalCalls === 1 ? "" : "s"} · {usd.format(totalCost)}
            </span>
          )}
        </span>
        {open ? (
          <ChevronUp className="w-5 h-5 text-outline shrink-0" />
        ) : (
          <ChevronDown className="w-5 h-5 text-outline shrink-0" />
        )}
      </button>
      {open && (
        <div className="px-4 pb-4 pt-0 border-t border-outline-variant/10">
          {isLoading && (
            <p className="text-sm text-on-surface-variant py-2">Loading…</p>
          )}
          {isError && (
            <p className="text-sm text-error py-2">
              {(error as Error)?.message ?? "Could not load usage."}
              <button
                type="button"
                onClick={() => void refetch()}
                className="ml-2 underline text-primary"
              >
                Retry
              </button>
            </p>
          )}
          {summary && !isLoading && (
            <div className="space-y-3 text-sm">
              <p className="text-on-surface-variant">
                <span className="text-on-surface font-semibold tabular-nums">{summary.total_calls}</span>{" "}
                LLM call{summary.total_calls === 1 ? "" : "s"} for this application · total{" "}
                <span className="text-on-surface font-semibold tabular-nums">{usd.format(summary.total_cost_usd)}</span>
              </p>
              <p className="text-xs text-on-surface-variant leading-relaxed">{summary.cost_note}</p>
              {summary.events.length === 0 ? (
                <p className="text-on-surface-variant">No logged calls yet. Generate, check, or review to see entries.</p>
              ) : (
                <ul className="max-h-64 overflow-y-auto space-y-2 pr-1">
                  {summary.events.map((ev) => (
                    <li
                      key={ev.event_id}
                      className={cn(
                        "rounded-lg border border-outline-variant/15 bg-surface/60 px-3 py-2",
                        "text-xs sm:text-sm"
                      )}
                    >
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <span className="font-medium text-on-surface">{ev.trigger_label}</span>
                        <span className="tabular-nums text-on-surface shrink-0">{usd.format(ev.cost_usd)}</span>
                      </div>
                      <div className="mt-1 text-on-surface-variant flex flex-wrap gap-x-3 gap-y-0.5">
                        <span>{ev.provider}</span>
                        <span className="truncate max-w-[12rem]" title={ev.model}>
                          {ev.model}
                        </span>
                        {ev.input_tokens != null && ev.output_tokens != null && (
                          <span className="tabular-nums">
                            in {ev.input_tokens.toLocaleString()} / out {ev.output_tokens.toLocaleString()} tok
                          </span>
                        )}
                        <span className="text-on-surface-variant/80">{costBasisLabel(ev.cost_basis)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
