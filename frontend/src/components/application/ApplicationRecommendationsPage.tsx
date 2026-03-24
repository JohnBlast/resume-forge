import { useState } from "react";
import { useOutletContext } from "react-router-dom";
import { Lock } from "lucide-react";
import { useUIStore } from "@/stores/uiStore";
import { useUpdateApplication } from "@/hooks/useApplications";
import CoachingEditor from "./CoachingEditor";
import CheckerResults from "./CheckerResults";
import ConsistencyCheckPanel from "./ConsistencyCheckPanel";
import AsIsAnalysisPanel from "./AsIsAnalysisPanel";
import AssessmentSidebar from "./AssessmentSidebar";
import WriteResumeToGoogle from "./WriteResumeToGoogle";
import type { ApplicationWorkspaceOutletContext } from "./workspaceOutletContext";
import BaselineComparisonBanner from "./BaselineComparisonBanner";

export default function ApplicationRecommendationsPage() {
  const ctx = useOutletContext<ApplicationWorkspaceOutletContext | undefined>();
  const app = ctx?.app;
  const currentVersionId = ctx?.currentVersionId ?? null;
  const setSelectedVersionId = ctx?.setSelectedVersionId ?? (() => {});
  const showLoadingOverlay = ctx?.showLoadingOverlay ?? false;
  const comparisonPending = ctx?.comparisonPending ?? false;
  const handleGenerateSuccess = ctx?.handleGenerateSuccess ?? (() => {});
  const versions = ctx?.versions ?? [];
  const updateApp = useUpdateApplication();
  const { activeWorkspaceTab, setActiveWorkspaceTab } = useUIStore();
  const [panelOpen, setPanelOpen] = useState(false);

  const hasVersion = !!currentVersionId;

  if (!app) return null;

  const openPanel = (tab: "checker" | "consistency" | "as_is") => {
    setActiveWorkspaceTab(tab);
    setPanelOpen(true);
  };

  const panelTabs = [
    { id: "checker" as const, label: "Checker" },
    { id: "consistency" as const, label: "Consistency" },
    { id: "as_is" as const, label: "As-is analysis" },
  ];

  if (!hasVersion) {
    return null;
  }

  const isBaselineLocked = app?.selected_resume_source === "baseline";
  const editorLocked = showLoadingOverlay || comparisonPending || isBaselineLocked;

  return (
    <div className="relative flex flex-col lg:flex-row gap-6 lg:gap-8 min-h-[calc(100vh-12rem)]">
      <div className="flex-1 min-w-0 w-full order-2 lg:order-1 space-y-4">
        <BaselineComparisonBanner appId={app.application_id} />
        {isBaselineLocked && (
          <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-3 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-sm">
              <Lock className="w-4 h-4 text-blue-600 shrink-0" />
              <span className="text-blue-900 font-medium">
                You selected your baseline resume. Editing is disabled.
              </span>
            </div>
            <button
              type="button"
              onClick={() =>
                void updateApp.mutateAsync({
                  id: app.application_id,
                  data: { selected_resume_source: "tailored" },
                })
              }
              className="text-xs font-medium text-primary hover:underline"
            >
              Switch to tailored
            </button>
          </div>
        )}
        <WriteResumeToGoogle
          appId={app.application_id}
          versionId={currentVersionId}
          disabled={editorLocked}
        />
        <CoachingEditor
          appId={app.application_id}
          versionId={currentVersionId}
          onSaveSuccess={setSelectedVersionId}
          onGenerateSuccess={handleGenerateSuccess}
          versions={versions}
          onVersionSelect={setSelectedVersionId}
          disabled={editorLocked}
        />
      </div>
      <div className="w-full lg:w-72 shrink-0 order-1 lg:order-2">
        <AssessmentSidebar
          appId={app.application_id}
          versionId={currentVersionId}
          onOpenPanel={openPanel}
          panelTabs={panelTabs}
          activeWorkspaceTab={activeWorkspaceTab}
          panelOpen={panelOpen}
          setPanelOpen={setPanelOpen}
          setActiveWorkspaceTab={setActiveWorkspaceTab}
          interactionLocked={editorLocked}
        />
      </div>

      {panelOpen && (
        <>
          <div
            className="fixed inset-0 bg-black/20 z-20 lg:hidden"
            aria-hidden
            onClick={() => setPanelOpen(false)}
          />
          <div className="fixed top-0 right-0 w-full sm:w-[28rem] h-full max-h-[100dvh] bg-surface-container-low shadow-xl z-30 flex flex-col border-l border-outline-variant/20">
            <div className="flex justify-between items-center shrink-0 px-4 pt-4 pb-3 border-b border-outline-variant/15">
              <span className="font-bold">{panelTabs.find((t) => t.id === activeWorkspaceTab)?.label}</span>
              <button
                type="button"
                onClick={() => setPanelOpen(false)}
                className="text-outline hover:text-on-surface text-xl leading-none"
              >
                ×
              </button>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto px-4 pb-6 pt-4">
              {activeWorkspaceTab === "checker" && (
                <CheckerResults appId={app.application_id} versionId={currentVersionId} />
              )}
              {activeWorkspaceTab === "consistency" && (
                <ConsistencyCheckPanel appId={app.application_id} versionId={currentVersionId} />
              )}
              {activeWorkspaceTab === "as_is" && (
                <AsIsAnalysisPanel appId={app.application_id} versionId={currentVersionId} />
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
