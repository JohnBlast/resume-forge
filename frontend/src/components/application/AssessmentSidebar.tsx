import { useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { ClipboardCheck, FileSearch, GitCompare, Scale } from "lucide-react";
import {
  useApplication,
  useApplicationVersion,
  useATSScore,
  usePostDecision,
} from "@/hooks/useApplications";
import ATSScore from "./ATSScore";
import { cn } from "@/utils/cn";

export type SidebarPanelTabId = "checker" | "consistency" | "as_is";

interface Props {
  appId: string;
  versionId: string | null;
  onOpenPanel: (tab: SidebarPanelTabId) => void;
  panelTabs?: Array<{ id: SidebarPanelTabId; label: string }>;
  activeWorkspaceTab?: string;
  panelOpen?: boolean;
  setPanelOpen?: (open: boolean) => void;
  setActiveWorkspaceTab?: (tab: SidebarPanelTabId) => void;
  /** When true (e.g. generation in progress), sidebar actions are disabled. */
  interactionLocked?: boolean;
}

export default function AssessmentSidebar({
  appId,
  versionId,
  onOpenPanel,
  panelTabs,
  activeWorkspaceTab,
  panelOpen,
  setPanelOpen,
  setActiveWorkspaceTab,
  interactionLocked = false,
}: Props) {
  const navigate = useNavigate();
  const { data: app } = useApplication(appId);
  const { data: version } = useApplicationVersion(appId, versionId ?? undefined);
  const { data: atsFresh } = useATSScore(appId, versionId ?? "", !!versionId);
  const postDecision = usePostDecision(appId, versionId ?? "");

  const atsScore = atsFresh?.score ?? version?.ats_score ?? app?.latest_ats_score ?? null;
  const missing = atsFresh?.missing_keywords ?? [];
  const checkerSummary = useMemo(() => {
    const sel = version?.selected_bullets ?? [];
    if (sel.length === 0) return null;
    const failed = sel.filter((b) => b.checker_status === "fail" || (b.checker_flag_reason && b.checker_status !== "dismissed"));
    const ok = sel.length - failed.length;
    return { ok, total: sel.length, failed: failed.length };
  }, [version?.selected_bullets]);

  return (
    <aside className="space-y-6 lg:sticky lg:top-20 h-fit">
      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low p-4 space-y-3">
        <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">Keyword coverage</h3>
        {atsScore != null ? (
          <ATSScore score={atsScore} />
        ) : (
          <p className="text-xs text-on-surface-variant">Run generation to compute ATS-style keyword match.</p>
        )}
        {missing.length > 0 && (
          <div>
            <p className="text-[10px] font-bold text-outline uppercase mb-1">Gaps</p>
            <div className="flex flex-wrap gap-1 max-h-24 overflow-y-auto">
              {missing.slice(0, 12).map((kw) => (
                <span key={kw} className="px-1.5 py-0.5 bg-rose-50 text-rose-700 text-[10px] rounded">
                  {kw}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low p-4 space-y-2">
        <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">HR fit</h3>
        {app?.latest_hr_score != null ? (
          <p className="text-2xl font-bold text-primary">{Math.round(app.latest_hr_score)}</p>
        ) : (
          <p className="text-xs text-on-surface-variant">No review yet.</p>
        )}
        <button
          type="button"
          onClick={() => navigate(`/applications/${appId}/hr-review`)}
          disabled={interactionLocked}
          className="w-full flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-lg border border-primary/30 text-primary hover:bg-primary/5 disabled:opacity-50 disabled:pointer-events-none"
        >
          <Scale className="w-4 h-4" />
          Start HR review
        </button>
        <button
          type="button"
          onClick={() => postDecision.mutate()}
          disabled={
            interactionLocked || !versionId || !version?.hr_report || postDecision.isPending
          }
          className="w-full flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-lg border border-outline-variant/40 text-on-surface hover:bg-surface-container-high disabled:opacity-50 disabled:pointer-events-none"
          title="Rule-based apply / no-go from HR + ATS (no extra LLM)"
        >
          {postDecision.isPending ? "…" : "Get decision"}
        </button>
      </div>

      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low p-4 space-y-2">
        <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">As-is vs tailored</h3>
        <p className="text-xs text-on-surface-variant">
          See which bullets match your bank verbatim, view diffs, and compare ATS with bank-only wording.
        </p>
        <button
          type="button"
          onClick={() => onOpenPanel("as_is")}
          disabled={interactionLocked}
          className="w-full flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-lg border border-primary/30 text-primary hover:bg-primary/5 disabled:opacity-50 disabled:pointer-events-none"
        >
          <GitCompare className="w-4 h-4" />
          Open as-is analysis
        </button>
      </div>

      <div className="rounded-2xl border border-outline-variant/20 bg-surface-container-low p-4 space-y-2">
        <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider">Verification</h3>
        {checkerSummary ? (
          <p className="text-sm text-on-surface">
            <span className="font-semibold text-emerald-700">{checkerSummary.ok}</span>
            <span className="text-on-surface-variant"> / {checkerSummary.total} bullets look clean</span>
            {checkerSummary.failed > 0 && (
              <span className="block text-xs text-rose-600 mt-1">{checkerSummary.failed} need attention</span>
            )}
          </p>
        ) : (
          <p className="text-xs text-on-surface-variant">Run the checker after you refine bullets.</p>
        )}
        <button
          type="button"
          onClick={() => onOpenPanel("checker")}
          disabled={interactionLocked}
          className={cn(
            "w-full flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-lg border",
            "border-outline-variant/40 hover:bg-surface-container disabled:opacity-50 disabled:pointer-events-none"
          )}
        >
          <ClipboardCheck className="w-4 h-4" />
          Open checker
        </button>
        <button
          type="button"
          onClick={() => onOpenPanel("consistency")}
          disabled={interactionLocked}
          className="w-full flex items-center justify-center gap-2 py-2 text-sm font-medium rounded-lg border border-outline-variant/40 hover:bg-surface-container disabled:opacity-50 disabled:pointer-events-none"
        >
          <FileSearch className="w-4 h-4" />
          Consistency check
        </button>
      </div>

      {panelTabs && setPanelOpen && setActiveWorkspaceTab && (
        <div className="flex flex-wrap items-center justify-center gap-2 px-2 py-2 bg-surface-container rounded-xl border border-outline-variant/20">
          {panelTabs.map((tab) => {
            const isActive = activeWorkspaceTab === tab.id && panelOpen;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setActiveWorkspaceTab(tab.id);
                  setPanelOpen(isActive ? false : true);
                }}
                disabled={interactionLocked}
                className={cn(
                  "px-3 py-1.5 text-sm font-medium rounded-lg transition-colors",
                  isActive ? "bg-primary text-white" : "hover:bg-surface-container-low",
                  interactionLocked && "opacity-50 pointer-events-none"
                )}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      )}
    </aside>
  );
}
