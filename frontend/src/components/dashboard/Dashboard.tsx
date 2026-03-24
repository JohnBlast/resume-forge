import { useState, useEffect, useCallback } from "react";
import { CheckSquare, LayoutGrid, List, Plus, Sparkles } from "lucide-react";
import {
  useApplications,
  useBulkCheck,
  useBulkReview,
  useBulkConsistencyCheck,
} from "@/hooks/useApplications";
import { useUIStore } from "@/stores/uiStore";
import KanbanBoard from "./KanbanBoard";
import ListView from "./ListView";
import NewApplicationModal from "./NewApplicationModal";
import { Select } from "@/components/common/Select";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import { DashboardSkeleton } from "@/components/common/Skeleton";

export default function Dashboard() {
  const { showArchived, setShowArchived, dashboardView, setDashboardView, kanbanSortBy, setKanbanSortBy } =
    useUIStore();
  const { data: applications = [], isLoading } = useApplications(showArchived);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [bulkSelectMode, setBulkSelectMode] = useState(false);
  const [selectedAppIds, setSelectedAppIds] = useState<Set<string>>(new Set());
  const [bulkConfirm, setBulkConfirm] = useState<
    { action: "check" | "review" | "consistency"; items: Array<{ appId: string; versionId: string }> } | null
  >(null);
  const bulkCheck = useBulkCheck();
  const bulkReview = useBulkReview();
  const bulkConsistency = useBulkConsistencyCheck();

  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "n") {
        e.preventDefault();
        setModalOpen(true);
      }
    },
    []
  );

  useEffect(() => {
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [handleKeyDown]);

  const filtered = applications.filter(
    (a) =>
      a.company_name.toLowerCase().includes(search.toLowerCase()) ||
      a.role_title.toLowerCase().includes(search.toLowerCase())
  );

  const toggleSelectApp = (appId: string) => {
    setSelectedAppIds((prev) => {
      const next = new Set(prev);
      if (next.has(appId)) next.delete(appId);
      else next.add(appId);
      return next;
    });
  };

  const selectedWithVersion = [...selectedAppIds].filter((id) => {
    const app = filtered.find((a) => a.application_id === id);
    return app?.latest_version_id;
  });

  const buildBulkItems = () =>
    selectedWithVersion.map((id) => {
      const app = filtered.find((a) => a.application_id === id)!;
      return { appId: id, versionId: app.latest_version_id! };
    });

  const handleBulkCheckClick = () => {
    const items = buildBulkItems();
    if (items.length === 0) return;
    setBulkConfirm({ action: "check", items });
  };

  const handleBulkReviewClick = () => {
    const items = buildBulkItems();
    if (items.length === 0) return;
    setBulkConfirm({ action: "review", items });
  };

  const handleBulkConsistencyClick = () => {
    const items = buildBulkItems();
    if (items.length === 0) return;
    setBulkConfirm({ action: "consistency", items });
  };

  const handleBulkConfirm = async () => {
    if (!bulkConfirm) return;
    const { action, items } = bulkConfirm;
    setBulkConfirm(null);
    if (action === "check") {
      await bulkCheck.mutateAsync(items);
    } else if (action === "review") {
      await bulkReview.mutateAsync(items);
    } else if (action === "consistency") {
      await bulkConsistency.mutateAsync(items);
    }
    setSelectedAppIds(new Set());
    setBulkSelectMode(false);
  };

  if (isLoading) {
    return <DashboardSkeleton />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row flex-wrap items-start sm:items-center justify-between gap-4">
        <h1 className="font-headline text-2xl font-bold text-on-surface">
          Applications
        </h1>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-on-surface-variant">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
              className="rounded"
            />
            Show archived
          </label>
          <input
            type="search"
            placeholder="Search..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="bg-surface-container-low border-none rounded-xl px-4 py-2 text-sm w-48"
          />
          <div className="flex rounded-lg overflow-hidden border border-outline-variant/20">
            <button
              onClick={() => setDashboardView("kanban")}
              className={`p-2 ${dashboardView === "kanban" ? "bg-primary text-white" : "bg-surface-container-low"}`}
            >
              <LayoutGrid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setDashboardView("list")}
              className={`p-2 ${dashboardView === "list" ? "bg-primary text-white" : "bg-surface-container-low"}`}
            >
              <List className="w-4 h-4" />
            </button>
          </div>
          {dashboardView === "kanban" && (
            <Select
              value={kanbanSortBy}
              onChange={(v) => setKanbanSortBy(v as "manual" | "company" | "ats" | "hr" | "updated")}
              options={[
                { value: "manual", label: "Order: Manual" },
                { value: "company", label: "Sort: Company" },
                { value: "ats", label: "Sort: ATS" },
                { value: "hr", label: "Sort: HR fit" },
                { value: "updated", label: "Sort: Last activity" },
              ]}
              size="sm"
              className="w-48"
            />
          )}
          <button
            onClick={() => {
              setBulkSelectMode((m) => !m);
              if (bulkSelectMode) setSelectedAppIds(new Set());
            }}
            className={`px-3 py-2 rounded-xl text-sm font-medium flex items-center gap-2 ${
              bulkSelectMode
                ? "bg-primary text-white"
                : "bg-surface-container-low hover:bg-surface-container-highest"
            }`}
          >
            <CheckSquare className="w-4 h-4" />
            {bulkSelectMode ? "Done" : "Bulk action"}
          </button>
          <button
            onClick={() => setModalOpen(true)}
            title="New Application (⌘N)"
            className="px-4 py-2 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta flex items-center gap-2"
          >
            <Plus className="w-4 h-4" />
            <span>New</span>
            <kbd className="hidden sm:inline-block text-[10px] font-mono bg-white/20 rounded px-1.5 py-0.5">⌘N</kbd>
          </button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="text-center py-16 bg-surface-container-low rounded-2xl">
          {search ? (
            <p className="text-on-surface-variant">No applications match your search.</p>
          ) : (
            <div className="max-w-lg mx-auto space-y-6">
              <div className="w-16 h-16 mx-auto rounded-2xl bg-primary/10 flex items-center justify-center">
                <Sparkles className="w-8 h-8 text-primary" />
              </div>
              <div>
                <h2 className="font-headline text-xl font-bold text-on-surface mb-2">
                  Welcome to ResumeForge
                </h2>
                <p className="text-on-surface-variant text-sm">
                  Get started in three steps to land your next role.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-left">
                <div className="p-4 rounded-xl bg-surface-container-lowest border border-outline-variant/20">
                  <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-primary/10 text-primary text-sm font-bold mb-2">1</span>
                  <p className="text-sm font-medium text-on-surface">Build your Bullet Bank</p>
                  <p className="text-xs text-on-surface-variant mt-1">Import or add your career achievements.</p>
                </div>
                <div className="p-4 rounded-xl bg-surface-container-lowest border border-outline-variant/20">
                  <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-primary/10 text-primary text-sm font-bold mb-2">2</span>
                  <p className="text-sm font-medium text-on-surface">Create an application</p>
                  <p className="text-xs text-on-surface-variant mt-1">Add a company and role you're targeting.</p>
                </div>
                <div className="p-4 rounded-xl bg-surface-container-lowest border border-outline-variant/20">
                  <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-primary/10 text-primary text-sm font-bold mb-2">3</span>
                  <p className="text-sm font-medium text-on-surface">Paste the JD & generate</p>
                  <p className="text-xs text-on-surface-variant mt-1">AI tailors your best bullets, summary, and skills.</p>
                </div>
              </div>
              <button
                onClick={() => setModalOpen(true)}
                className="px-6 py-2.5 bg-gradient-to-br from-primary to-primary-container text-white rounded-xl font-semibold shadow-cta"
              >
                Create your first application
              </button>
            </div>
          )}
        </div>
      ) : (
        <>
          {bulkSelectMode && selectedAppIds.size > 0 && (
            <div className="p-4 rounded-2xl bg-surface-container-low/80 border border-outline-variant/20 flex flex-wrap items-center gap-3">
              <span className="text-sm font-medium text-on-surface">
                {selectedAppIds.size} selected
              </span>
              <button
                onClick={handleBulkCheckClick}
                disabled={
                  selectedWithVersion.length === 0 || bulkCheck.isPending
                }
                className="px-3 py-1.5 bg-surface-container-high hover:bg-surface-container-highest rounded-lg text-sm font-medium disabled:opacity-50"
              >
                {bulkCheck.isPending ? "Running…" : "Checker"}
              </button>
              <button
                onClick={handleBulkReviewClick}
                disabled={
                  selectedWithVersion.length === 0 || bulkReview.isPending
                }
                className="px-3 py-1.5 bg-surface-container-high hover:bg-surface-container-highest rounded-lg text-sm font-medium disabled:opacity-50"
              >
                {bulkReview.isPending ? "Running…" : "HR Report"}
              </button>
              <button
                onClick={handleBulkConsistencyClick}
                disabled={
                  selectedWithVersion.length === 0 || bulkConsistency.isPending
                }
                className="px-3 py-1.5 bg-surface-container-high hover:bg-surface-container-highest rounded-lg text-sm font-medium disabled:opacity-50"
              >
                {bulkConsistency.isPending ? "Running…" : "Consistency"}
              </button>
            </div>
          )}
          {dashboardView === "kanban" ? (
            <KanbanBoard
              applications={filtered}
              sortBy={kanbanSortBy}
              onSortChange={setKanbanSortBy}
              selectable={bulkSelectMode}
              selectedIds={selectedAppIds}
              onSelect={toggleSelectApp}
            />
          ) : (
            <ListView
              applications={filtered}
              selectable={bulkSelectMode}
              selectedIds={selectedAppIds}
              onSelect={toggleSelectApp}
            />
          )}
        </>
      )}

      {modalOpen && (
        <NewApplicationModal onClose={() => setModalOpen(false)} />
      )}

      {bulkConfirm && (
        <ConfirmationModal
          title={
            bulkConfirm.action === "check"
              ? "Run Checker"
              : bulkConfirm.action === "review"
                ? "Run HR Report"
                : "Run Consistency Check"
          }
          message={
            `This will run ${bulkConfirm.action} on ${bulkConfirm.items.length} application(s).\n\n` +
            bulkConfirm.items
              .map(({ appId }) => {
                const app = filtered.find((a) => a.application_id === appId);
                return app ? `• ${app.company_name} — ${app.role_title}` : appId;
              })
              .join("\n")
          }
          confirmLabel={
            bulkConfirm.action === "check"
              ? "Run Checker"
              : bulkConfirm.action === "review"
                ? "Run HR Report"
                : "Run Consistency Check"
          }
          onConfirm={handleBulkConfirm}
          onCancel={() => setBulkConfirm(null)}
          isLoading={
            bulkCheck.isPending ||
            bulkReview.isPending ||
            bulkConsistency.isPending
          }
        />
      )}
    </div>
  );
}
