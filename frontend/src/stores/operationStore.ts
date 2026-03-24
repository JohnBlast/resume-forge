import { create } from "zustand";
import { persist } from "zustand/middleware";

export type WorkspaceOperation = "check" | "review" | "consistency" | "comparison";

const STALE_MS = 300_000; // 5 minutes

interface OperationState {
  inProgress: string[];
  /** Timestamps in ms for each operation key (appId:op) */
  timestamps: Record<string, number>;
  add: (appId: string, op: WorkspaceOperation) => void;
  remove: (appId: string, op: WorkspaceOperation) => void;
  removeStale: (maxAgeMs?: number) => void;
  isAnyInProgress: (appId: string) => boolean;
  hasOp: (appId: string, op: WorkspaceOperation) => boolean;
}

const key = (appId: string, op: WorkspaceOperation) => `${appId}:${op}`;

function migrateState(state: unknown): { inProgress: string[]; timestamps: Record<string, number> } {
  const partial = state as Partial<OperationState>;
  const inProgress = Array.isArray(partial?.inProgress) ? partial.inProgress : [];
  const timestamps = partial?.timestamps && typeof partial.timestamps === "object"
    ? { ...partial.timestamps }
    : {};
  return { inProgress, timestamps };
}

export const useOperationStore = create<OperationState>()(
  persist(
    (set, get) => ({
      inProgress: [],
      timestamps: {},

      add: (appId, op) =>
        set((s) => {
          const k = key(appId, op);
          const next = s.inProgress.includes(k) ? s.inProgress : [...s.inProgress, k];
          const nextTs = { ...s.timestamps, [k]: Date.now() };
          return { inProgress: next, timestamps: nextTs };
        }),

      remove: (appId, op) =>
        set((s) => {
          const k = key(appId, op);
          const next = s.inProgress.filter((entry) => entry !== k);
          const { [k]: _, ...nextTs } = s.timestamps;
          return { inProgress: next, timestamps: nextTs };
        }),

      removeStale: (maxAgeMs = STALE_MS) =>
        set((s) => {
          const now = Date.now();
          const cutoff = now - maxAgeMs;
          const toRemove = Object.entries(s.timestamps)
            .filter(([, at]) => at < cutoff)
            .map(([k]) => k);
          if (toRemove.length === 0) return s;
          const next = s.inProgress.filter((entry) => !toRemove.includes(entry));
          const nextTs = { ...s.timestamps };
          toRemove.forEach((k) => delete nextTs[k]);
          return { inProgress: next, timestamps: nextTs };
        }),

      isAnyInProgress: (appId) => {
        const keys = get().inProgress;
        return (["check", "review", "consistency"] as const).some((o) =>
          keys.includes(`${appId}:${o}`)
        );
      },
      hasOp: (appId, op) => get().inProgress.includes(key(appId, op)),
    }),
    {
      name: "resumeforge-operations",
      migrate: (persisted) => {
        try {
          const migrated = migrateState(persisted);
          const now = Date.now();
          const cutoff = now - STALE_MS;
          const toRemove = migrated.inProgress.filter((k) => {
            const at = migrated.timestamps[k];
            return at == null || at < cutoff;
          });
          if (toRemove.length > 0) {
            migrated.inProgress = migrated.inProgress.filter((e) => !toRemove.includes(e));
            toRemove.forEach((k) => delete migrated.timestamps[k]);
          }
          return migrated;
        } catch {
          return { inProgress: [], timestamps: {} };
        }
      },
      version: 2,
    }
  )
);
