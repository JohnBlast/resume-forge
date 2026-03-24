import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useIsMutating } from "@tanstack/react-query";
import { useUIStore, type ListSortBy } from "@/stores/uiStore";
import { Archive, Loader2, Trash2 } from "lucide-react";
import { useUpdateApplication, useArchiveApplication, useDeleteApplication } from "@/hooks/useApplications";
import { useGenerationStore } from "@/stores/generationStore";
import { formatApplicationTime } from "@/utils/formatDate";
import { Select } from "@/components/common/Select";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import type { Application } from "@/types";

interface Props {
  applications: Application[];
  selectable?: boolean;
  selectedIds?: Set<string>;
  onSelect?: (appId: string) => void;
}

const STATUSES: Application["status"][] = ["Preparing", "Applied", "Interview", "Rejected"];

function ListViewRow({
  app,
  onArchive,
  onDelete,
  onNavigate,
  selectable,
  isSelected,
  onSelect,
}: {
  app: Application;
  onArchive: () => void;
  onDelete: () => void;
  onNavigate: () => void;
  selectable?: boolean;
  isSelected?: boolean;
  onSelect?: (appId: string) => void;
}) {
  const updateApp = useUpdateApplication();
  const isGenerating = useGenerationStore((s) => s.isGenerating(app.application_id));
  const generatePending = useIsMutating({ mutationKey: ["generate", app.application_id] }) > 0;
  const showProcessing = isGenerating || generatePending;
  const isRegenerating = !!app.latest_version_id;

  return (
    <tr
      className={`hover:bg-primary/5 transition-colors cursor-pointer ${
        app.is_archived ? "opacity-60" : ""
      } ${isSelected ? "bg-primary/5" : ""}`}
      onClick={selectable ? () => onSelect?.(app.application_id) : onNavigate}
    >
      {selectable && (
        <td className="py-3 pl-4 pr-2 w-8" onClick={(e) => e.stopPropagation()}>
          <input
            type="checkbox"
            checked={isSelected}
            onChange={() => onSelect?.(app.application_id)}
            className="rounded accent-primary cursor-pointer"
          />
        </td>
      )}
      <td className="py-3 px-4 font-medium text-on-surface">{app.company_name}</td>
      <td className="py-3 px-4 text-on-surface-variant">{app.role_title}</td>
      <td className="py-3 px-4" onClick={(e) => e.stopPropagation()}>
        {showProcessing ? (
          <span className="text-xs text-primary flex items-center gap-1 shrink-0">
            <Loader2 className="w-3 h-3 animate-spin" />
            {isRegenerating ? "Regenerating…" : "Processing"}
          </span>
        ) : (
          <Select
            value={app.status}
            onChange={(v) =>
              updateApp.mutate({
                id: app.application_id,
                data: { status: v as Application["status"] },
              })
            }
            options={STATUSES.map((s) => ({ value: s, label: s }))}
            size="sm"
            className="min-w-[7rem]"
          />
        )}
      </td>
      <td className="py-3 px-4">
        {app.latest_hr_score != null ? Math.round(app.latest_hr_score) : "—"}
      </td>
      <td className="py-3 px-4">
        {app.latest_ats_score != null ? app.latest_ats_score : "—"}
      </td>
      <td className="py-3 px-4 text-[10px] text-outline">
        {formatApplicationTime(app)}
      </td>
      <td className="py-3 px-4" onClick={(e) => e.stopPropagation()}>
        <div className="flex gap-1 items-center">
          <button
            onClick={onArchive}
            className="p-1.5 rounded hover:bg-surface-container-low text-outline"
            title={app.is_archived ? "Unarchive" : "Archive"}
          >
            <Archive className="w-4 h-4" />
          </button>
          <button
            onClick={onDelete}
            className="p-1.5 rounded hover:bg-surface-container-low text-rose-500"
            title="Delete"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </td>
    </tr>
  );
}

export default function ListView({ applications, selectable, selectedIds = new Set(), onSelect }: Props) {
  const { listSortBy: sort, setListSortBy: setSort } = useUIStore();
  const [confirmAction, setConfirmAction] = useState<
    { app: Application; action: "archive" | "unarchive" | "delete" } | null
  >(null);
  const archiveApp = useArchiveApplication();
  const deleteApp = useDeleteApplication();
  const navigate = useNavigate();

  const sorted = [...applications].sort((a, b) => {
    switch (sort) {
      case "company":
        return (a.company_name || "").localeCompare(b.company_name || "");
      case "role":
        return (a.role_title || "").localeCompare(b.role_title || "");
      case "status":
        return (a.status || "").localeCompare(b.status || "");
      case "ats":
        return (b.latest_ats_score ?? 0) - (a.latest_ats_score ?? 0);
      case "hr":
        return (b.latest_hr_score ?? 0) - (a.latest_hr_score ?? 0);
      case "updated":
      default:
        return new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime();
    }
  });

  const Th = ({ k, label }: { k: ListSortBy; label: string }) => (
    <th
      onClick={() => setSort(k)}
      className="text-left py-3 px-4 text-[10px] font-bold text-outline uppercase tracking-wider cursor-pointer hover:bg-surface-container-low"
    >
      {label}
    </th>
  );

  return (
    <div className="bg-surface-container-lowest rounded-2xl border border-outline-variant/10 overflow-hidden overflow-x-auto">
      <table className="w-full min-w-[640px]">
        <thead className="bg-surface-container-low">
          <tr>
            {selectable && (
              <th className="py-3 pl-4 pr-2 w-8" />
            )}
            <Th k="company" label="Company" />
            <Th k="role" label="Role" />
            <Th k="status" label="Status" />
            <Th k="hr" label="HR" />
            <Th k="ats" label="ATS" />
            <Th k="updated" label="Updated" />
            <th className="text-left py-3 px-4 text-[10px] font-bold text-outline uppercase tracking-wider w-32">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-outline-variant/10">
          {sorted.map((app) => (
            <ListViewRow
              key={app.application_id}
              app={app}
              onArchive={() =>
                setConfirmAction({
                  app,
                  action: app.is_archived ? "unarchive" : "archive",
                })
              }
              onDelete={() => setConfirmAction({ app, action: "delete" })}
              onNavigate={() => navigate(`/applications/${app.application_id}`)}
              selectable={selectable}
              isSelected={selectedIds.has(app.application_id)}
              onSelect={onSelect}
            />
          ))}
        </tbody>
      </table>
      {confirmAction && (
        <ConfirmationModal
          title={
            confirmAction.action === "delete"
              ? "Delete Application"
              : confirmAction.action === "archive"
                ? "Archive Application"
                : "Unarchive Application"
          }
          message={
            confirmAction.action === "delete"
              ? `Permanently delete "${confirmAction.app.company_name}" - ${confirmAction.app.role_title}? This cannot be undone.`
              : confirmAction.action === "archive"
                ? `Archive "${confirmAction.app.company_name}"? You can unarchive it later.`
                : `Unarchive "${confirmAction.app.company_name}"? It will appear in your main list again.`
          }
          confirmLabel={
            confirmAction.action === "delete"
              ? "Delete"
              : confirmAction.action === "archive"
                ? "Archive"
                : "Unarchive"
          }
          destructive={confirmAction.action === "delete"}
          onConfirm={async () => {
            if (confirmAction.action === "delete") {
              await deleteApp.mutateAsync(confirmAction.app.application_id);
            } else {
              await archiveApp.mutateAsync({
                id: confirmAction.app.application_id,
                archived: confirmAction.action === "archive",
              });
            }
            setConfirmAction(null);
          }}
          onCancel={() => setConfirmAction(null)}
          isLoading={archiveApp.isPending || deleteApp.isPending}
        />
      )}
    </div>
  );
}
