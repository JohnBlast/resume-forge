import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { DragDropContext, Droppable, Draggable, DropResult } from "@hello-pangea/dnd";
import { GripVertical } from "lucide-react";
import { useUpdateApplication, useReorderApplications } from "@/hooks/useApplications";
import ApplicationCard from "./ApplicationCard";
import type { Application } from "@/types";
import type { KanbanSortBy } from "@/stores/uiStore";

const STATUS_COLUMNS: { id: Application["status"]; label: string }[] = [
  { id: "Preparing", label: "Preparing" },
  { id: "Applied", label: "Applied" },
  { id: "Interview", label: "Interview" },
  { id: "Rejected", label: "Rejected" },
];

interface Props {
  applications: Application[];
  sortBy?: KanbanSortBy;
  onSortChange?: (sort: KanbanSortBy) => void;
  selectable?: boolean;
  selectedIds?: Set<string>;
  onSelect?: (appId: string) => void;
}

function reorder<T>(list: T[], startIndex: number, endIndex: number): T[] {
  const result = [...list];
  const [removed] = result.splice(startIndex, 1);
  result.splice(endIndex, 0, removed);
  return result;
}

function sortByCriteria(apps: Application[], sortBy: KanbanSortBy): Application[] {
  if (sortBy === "manual") return apps; // Preserve API order (sort_order) for drag-to-reorder
  const sorted = [...apps];
  if (sortBy === "company") {
    sorted.sort((a, b) =>
      (a.company_name ?? "").localeCompare(b.company_name ?? "", undefined, { sensitivity: "base" })
    );
  } else if (sortBy === "ats") {
    sorted.sort((a, b) => (b.latest_ats_score ?? -1) - (a.latest_ats_score ?? -1));
  } else if (sortBy === "hr") {
    sorted.sort((a, b) => (b.latest_hr_score ?? -1) - (a.latest_hr_score ?? -1));
  } else if (sortBy === "updated") {
    sorted.sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime());
  }
  return sorted;
}

export default function KanbanBoard({
  applications,
  sortBy = "manual",
  onSortChange,
  selectable,
  selectedIds = new Set(),
  onSelect,
}: Props) {
  const updateApp = useUpdateApplication();
  const reorderApps = useReorderApplications();
  const [pendingStatus, setPendingStatus] = useState<Record<string, Application["status"]>>({});
  const [pendingOrder, setPendingOrder] = useState<Record<string, string[]>>({});
  const pendingRef = useRef(pendingStatus);
  pendingRef.current = pendingStatus;

  useEffect(() => {
    if (sortBy !== "manual") setPendingOrder({});
  }, [sortBy]);

  const activeApps = applications.filter((a) => !a.is_archived);
  const archivedApps = applications.filter((a) => a.is_archived);

  const appsWithPendingStatus = activeApps.map((a) => ({
    ...a,
    status: (pendingRef.current[a.application_id] ?? a.status) as Application["status"],
  }));

  const byStatusBase = useMemo(
    () =>
      STATUS_COLUMNS.reduce<Record<string, Application[]>>((acc, c) => {
        const colApps = appsWithPendingStatus.filter((a) => a.status === c.id);
        acc[c.id] = sortByCriteria(colApps, sortBy);
        return acc;
      }, {}),
    [appsWithPendingStatus, sortBy]
  );

  const byStatus = useMemo(() => {
    const result: Record<string, Application[]> = {};
    const appMap = new Map(appsWithPendingStatus.map((a) => [a.application_id, a]));
    for (const col of STATUS_COLUMNS) {
      const base = byStatusBase[col.id] ?? [];
      const pending = pendingOrder[col.id];
      if (pending?.length) {
        result[col.id] = pending
          .map((id) => appMap.get(id))
          .filter((a): a is Application => a != null && a.status === col.id);
      } else {
        result[col.id] = base;
      }
    }
    return result;
  }, [byStatusBase, pendingOrder, appsWithPendingStatus]);

  const onDragEnd = useCallback(
    (result: DropResult) => {
      if (!result.destination) return;
      const { source, destination } = result;
      const appId = result.draggableId;
      const status = destination.droppableId as Application["status"];
      const app = applications.find((a) => a.application_id === appId);
      if (!app) return;

      if (source.droppableId === destination.droppableId) {
        if (source.index === destination.index) return;
        const colApps = byStatus[status] ?? [];
        const reordered = reorder(colApps, source.index, destination.index);
        const newOrder = reordered.map((a) => a.application_id);

        if (sortBy !== "manual") onSortChange?.("manual");
        setPendingOrder((prev) => ({ ...prev, [status]: newOrder }));
        reorderApps.mutate(
          { status, applicationIds: newOrder },
          {
            onSettled: () => {
              setPendingOrder((prev) => {
                const next = { ...prev };
                delete next[status];
                return next;
              });
            },
          }
        );
      } else {
        setPendingStatus((prev) => ({ ...prev, [appId]: status }));
        updateApp.mutate(
          { id: appId, data: { status } },
          {
            onSettled: () => {
              setPendingStatus((prev) => {
                const next = { ...prev };
                delete next[appId];
                return next;
              });
            },
          }
        );
      }
    },
    [applications, byStatus, sortBy, onSortChange, updateApp, reorderApps]
  );

  return (
    <DragDropContext onDragEnd={onDragEnd}>
      <div className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {STATUS_COLUMNS.map((col) => (
          <div
            key={col.id}
            className="bg-surface-container-low/50 rounded-2xl p-4 min-h-[200px]"
          >
            <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-3">
              {col.label}{" "}
              <span className="text-on-surface-variant">
                ({byStatus[col.id]?.length ?? 0})
              </span>
            </h3>
            <Droppable droppableId={col.id}>
              {(provided) => (
                <div
                  ref={provided.innerRef}
                  {...provided.droppableProps}
                  className="space-y-3 min-h-[100px]"
                >
                  {(byStatus[col.id] ?? []).map((app, i) => (
                    <Draggable
                      key={app.application_id}
                      draggableId={app.application_id}
                      index={i}
                    >
                      {(p) => (
                        <div
                          ref={p.innerRef}
                          {...p.draggableProps}
                          className="flex items-start gap-1 group/card"
                        >
                          <div
                            {...p.dragHandleProps}
                            className="mt-4 p-1 rounded cursor-grab active:cursor-grabbing opacity-40 group-hover/card:opacity-70 touch-none"
                            aria-label="Drag to move"
                          >
                            <GripVertical className="w-4 h-4 text-outline" />
                          </div>
                          <div className="flex-1 min-w-0">
                            <ApplicationCard
                              application={app}
                              selectable={selectable}
                              isSelected={selectedIds.has(app.application_id)}
                              onSelect={onSelect}
                            />
                          </div>
                        </div>
                      )}
                    </Draggable>
                  ))}
                  {provided.placeholder}
                </div>
              )}
            </Droppable>
          </div>
        ))}
        </div>
        {archivedApps.length > 0 && (
          <div className="bg-surface-container-low/50 rounded-2xl p-4 min-h-[100px] opacity-75">
            <h3 className="text-[10px] font-bold text-outline uppercase tracking-wider mb-3">
              Archived ({archivedApps.length})
            </h3>
            <div className="flex flex-wrap gap-3">
              {archivedApps.map((app) => (
                <ApplicationCard
                  key={app.application_id}
                  application={app}
                  selectable={selectable}
                  isSelected={selectedIds.has(app.application_id)}
                  onSelect={onSelect}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </DragDropContext>
  );
}
