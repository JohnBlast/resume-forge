import { create } from "zustand";

const MAX_CONCURRENT = 5;
const SESSION_KEY = "resumeforge-generations-v3";

interface GeneratingState {
  baselineVersionId: string | null;
  addedAt: number;
}

interface GenerationState {
  generatingByAppId: Record<string, GeneratingState>;
  addGenerating: (appId: string, baselineVersionId?: string | null) => void;
  removeGenerating: (appId: string) => void;
  reconcileFromServer: (
    applications: Array<{ application_id: string; latest_version_id?: string | null }>
  ) => void;
  isGenerating: (appId: string) => boolean;
  canStartMore: () => boolean;
  count: () => number;
}

const STALE_MS = 2 * 60 * 1000;
const STALE_MS_NO_VERSIONS = 90 * 1000;

function loadInitialGeneratingState(): Record<string, GeneratingState> {
  try {
    sessionStorage.removeItem("resumeforge-generations-v2");
    const stored = sessionStorage.getItem(SESSION_KEY);
    if (stored) {
      const parsed = JSON.parse(stored) as Record<string, GeneratingState>;
      // Prune entries older than STALE_MS on load
      const now = Date.now();
      const pruned: Record<string, GeneratingState> = {};
      for (const [k, v] of Object.entries(parsed)) {
        if (v?.addedAt && now - v.addedAt < STALE_MS) {
          pruned[k] = v;
        }
      }
      return pruned;
    }
  } catch {
    /* ignore */
  }
  return {};
}

function persistGeneratingState(state: Record<string, GeneratingState>): void {
  try {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(state));
  } catch {
    // no-op for storage quota/private mode failures
  }
}

export const useGenerationStore = create<GenerationState>((set, get) => ({
  generatingByAppId: loadInitialGeneratingState(),

  addGenerating: (appId, baselineVersionId = null) =>
    set((s) => {
      const next = {
        ...s.generatingByAppId,
        [appId]: { baselineVersionId, addedAt: Date.now() },
      };
      persistGeneratingState(next);
      return { generatingByAppId: next };
    }),

  removeGenerating: (appId) =>
    set((s) => {
      const next = { ...s.generatingByAppId };
      delete next[appId];
      persistGeneratingState(next);
      return { generatingByAppId: next };
    }),

  reconcileFromServer: (applications) =>
    set((s) => {
      const next = { ...s.generatingByAppId };
      let changed = false;
      const now = Date.now();
      for (const appId of Object.keys(next)) {
        const active = next[appId];
        if (!active) continue;
        const app = applications.find((a) => a.application_id === appId);
        if (!app) {
          delete next[appId];
          changed = true;
          continue;
        }
        const latest = app.latest_version_id ?? null;
        if (latest !== active.baselineVersionId) {
          delete next[appId];
          changed = true;
          continue;
        }
        const addedAt = active.addedAt ?? 0;
        const limit =
          latest === null && active.baselineVersionId === null
            ? STALE_MS_NO_VERSIONS
            : STALE_MS;
        if (now - addedAt >= limit) {
          delete next[appId];
          changed = true;
        }
      }
      if (changed) {
        persistGeneratingState(next);
        return { generatingByAppId: next };
      }
      return s;
    }),

  isGenerating: (appId) => !!get().generatingByAppId[appId],

  canStartMore: () => Object.keys(get().generatingByAppId).length < MAX_CONCURRENT,

  count: () => Object.keys(get().generatingByAppId).length,
}));
