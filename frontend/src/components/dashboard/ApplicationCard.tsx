import { useState, useRef, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useIsMutating } from "@tanstack/react-query";
import { Loader2, MoreVertical } from "lucide-react";
import { formatApplicationTime } from "@/utils/formatDate";
import ConfirmationModal from "@/components/common/ConfirmationModal";
import { useArchiveApplication, useDeleteApplication } from "@/hooks/useApplications";
import { useGenerationStore } from "@/stores/generationStore";
import { useOperationStore } from "@/stores/operationStore";
import type { Application } from "@/types";

interface Props {
  application: Pick<
    Application,
    | "application_id"
    | "company_name"
    | "role_title"
    | "status"
    | "latest_ats_score"
    | "latest_hr_score"
    | "updated_at"
    | "status_updated_at"
    | "still_active"
    | "is_archived"
    | "jd_text"
    | "dynamic_prompt"
    | "company_profile"
    | "latest_version_id"
  >;
  selectable?: boolean;
  isSelected?: boolean;
  onSelect?: (appId: string) => void;
}

function HRScoreRing({ score }: { score: number }) {
  const pct = Math.min(100, Math.max(0, score));
  const color =
    pct < 50 ? "text-rose-500" : pct < 75 ? "text-amber-500" : "text-emerald-500";
  return (
    <div className="relative w-10 h-10" title="HR Fit score (hiring manager assessment)">
      <svg className="w-10 h-10 -rotate-90" viewBox="0 0 36 36">
        <path
          className="text-slate-200"
          stroke="currentColor"
          strokeWidth="3"
          fill="none"
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
        />
        <path
          className={color}
          stroke="currentColor"
          strokeWidth="3"
          strokeDasharray={`${pct}, 100`}
          fill="none"
          strokeLinecap="round"
          d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
        />
      </svg>
      <span className="absolute inset-0 flex items-center justify-center text-[10px] font-bold">
        {Math.round(score)}
      </span>
    </div>
  );
}

function ATSPill({ score }: { score: number }) {
  return (
    <span
      className="px-2 py-0.5 text-[10px] font-medium rounded border border-outline-variant/50 bg-surface-container-low text-on-surface-variant"
      title="ATS keyword match score"
    >
      ATS {Math.round(score)}
    </span>
  );
}

export default function ApplicationCard({
  application,
  selectable,
  isSelected,
  onSelect,
}: Props) {
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [menuOpen]);

  const [confirmAction, setConfirmAction] = useState<
    "archive" | "unarchive" | "delete" | null
  >(null);
  const archiveApp = useArchiveApplication();
  const deleteApp = useDeleteApplication();
  const isGenerating = useGenerationStore((s) => s.isGenerating(application.application_id));
  const generateMutationPending =
    useIsMutating({ mutationKey: ["generate", application.application_id] }) > 0;
  const isOperationInProgress = useOperationStore((s) =>
    s.isAnyInProgress(application.application_id)
  );
  const showProcessing = isGenerating || generateMutationPending || isOperationInProgress;
  const isRegenerating = !!application.latest_version_id;
  const stillActive = application.still_active === false;
  const isArchived = application.is_archived ?? false;
  const handleConfirm = async () => {
    if (!confirmAction) return;
    if (confirmAction === "delete") {
      await deleteApp.mutateAsync(application.application_id);
    } else {
      await archiveApp.mutateAsync({
        id: application.application_id,
        archived: confirmAction === "archive",
      });
    }
    setConfirmAction(null);
    setMenuOpen(false);
  };

  return (
    <div
      onClick={() =>
        selectable ? onSelect?.(application.application_id) : navigate(`/applications/${application.application_id}`)
      }
      className={`relative bg-surface-container-lowest rounded-2xl p-4 shadow-tonal cursor-pointer hover:shadow-md transition-shadow ${
        isArchived ? "opacity-60" : ""
      } ${isSelected ? "ring-2 ring-primary" : ""}`}
    >
      {selectable && (
        <div
          className="absolute top-3 left-3 z-10"
          onClick={(e) => {
            e.stopPropagation();
            onSelect?.(application.application_id);
          }}
        >
          <input
            type="checkbox"
            checked={!!isSelected}
            onChange={() => onSelect?.(application.application_id)}
            onClick={(e) => e.stopPropagation()}
            className="rounded border-outline-variant"
          />
        </div>
      )}
      <div className={`flex items-start justify-between gap-2 ${selectable ? "pl-6" : ""}`}>
        <div className="min-w-0 flex-1">
          <h3 className="font-headline font-bold text-on-surface truncate">
            {application.company_name}
          </h3>
          <p className="text-sm text-on-surface-variant truncate">
            {application.role_title}
          </p>
        </div>
        <div ref={menuRef} className="relative flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
          {application.latest_hr_score != null ? (
            <HRScoreRing score={application.latest_hr_score} />
          ) : application.latest_ats_score != null ? (
            <ATSPill score={application.latest_ats_score} />
          ) : null}
          <button
            onClick={() => setMenuOpen((v) => !v)}
            className="p-1 rounded hover:bg-surface-container-low text-outline"
          >
            <MoreVertical className="w-4 h-4" />
          </button>
          {menuOpen && (
            <div
              className="absolute top-full right-0 mt-1 bg-surface-container-lowest rounded-lg shadow-lg border border-outline-variant/20 py-1 z-20 min-w-[140px]"
              onClick={(e) => e.stopPropagation()}
            >
              {selectable && (
                <button
                  onClick={() => {
                    setMenuOpen(false);
                    navigate(`/applications/${application.application_id}`);
                  }}
                  className="w-full text-left px-4 py-2 text-sm hover:bg-surface-container-low"
                >
                  Open
                </button>
              )}
              <button
                onClick={() => {
                  setConfirmAction(isArchived ? "unarchive" : "archive");
                  setMenuOpen(false);
                }}
                className="w-full text-left px-4 py-2 text-sm hover:bg-surface-container-low"
              >
                {isArchived ? "Unarchive" : "Archive"}
              </button>
              <button
                onClick={() => {
                  setConfirmAction("delete");
                  setMenuOpen(false);
                }}
                className="w-full text-left px-4 py-2 text-sm hover:bg-surface-container-low text-rose-600"
              >
                Delete
              </button>
            </div>
          )}
        </div>
      </div>
      <div className="flex items-center gap-2 mt-2 flex-wrap">
        {showProcessing && (
          <span className="px-2 py-0.5 bg-primary/10 text-primary border border-primary/30 text-xs font-medium rounded flex items-center gap-1 shrink-0">
            <Loader2 className="w-3 h-3 animate-spin" />
            {isRegenerating ? "Regenerating…" : "Processing"}
          </span>
        )}
        {application.latest_version_id &&
          application.latest_hr_score == null &&
          !showProcessing && (
            <span className="px-2 py-0.5 bg-amber-50 text-amber-700 border border-amber-200 text-xs font-medium rounded">
              HR Fit pending
            </span>
          )}
        {application.latest_hr_score != null && application.latest_ats_score != null && (
          <ATSPill score={application.latest_ats_score} />
        )}
        {stillActive && (
          <span className="px-2 py-0.5 bg-amber-50 text-amber-600 border border-amber-100 text-xs font-medium rounded">
            Still active?
          </span>
        )}
      </div>
      <p className="text-[10px] text-outline mt-2">
        {formatApplicationTime(application)}
      </p>

      {confirmAction && (
        <ConfirmationModal
          title={
            confirmAction === "delete"
              ? "Delete Application"
              : confirmAction === "archive"
                ? "Archive Application"
                : "Unarchive Application"
          }
          message={
            confirmAction === "delete"
              ? "This will permanently delete this application and all its versions. This cannot be undone."
              : confirmAction === "archive"
                ? "Archive this application? You can unarchive it later from the archived list."
                : "Unarchive this application? It will appear in your main list again."
          }
          confirmLabel={
            confirmAction === "delete" ? "Delete" : confirmAction === "archive" ? "Archive" : "Unarchive"
          }
          destructive={confirmAction === "delete"}
          onConfirm={handleConfirm}
          onCancel={() => setConfirmAction(null)}
          isLoading={archiveApp.isPending || deleteApp.isPending}
        />
      )}
    </div>
  );
}
