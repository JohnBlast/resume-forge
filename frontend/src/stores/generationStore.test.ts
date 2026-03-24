import { describe, it, expect, beforeEach, vi } from "vitest";

const SESSION_KEY = "resumeforge-generations-v3";

// We need to reset the module between tests so the store re-reads sessionStorage.
// vi.resetModules() + dynamic import achieves this.

function mockSessionStorage() {
  const store: Record<string, string> = {};
  return {
    getItem: vi.fn((key: string) => store[key] ?? null),
    setItem: vi.fn((key: string, val: string) => {
      store[key] = val;
    }),
    removeItem: vi.fn((key: string) => {
      delete store[key];
    }),
    clear: vi.fn(() => {
      for (const k of Object.keys(store)) delete store[k];
    }),
    get length() {
      return Object.keys(store).length;
    },
    key: vi.fn((i: number) => Object.keys(store)[i] ?? null),
    _store: store,
  };
}

describe("generationStore — sessionStorage persistence", () => {
  let storage: ReturnType<typeof mockSessionStorage>;

  beforeEach(() => {
    vi.resetModules();
    storage = mockSessionStorage();
    vi.stubGlobal("sessionStorage", storage);
  });

  it("restores generation state from sessionStorage on load", async () => {
    const now = Date.now();
    const state = { app_1: { baselineVersionId: "ver_old", addedAt: now } };
    storage._store[SESSION_KEY] = JSON.stringify(state);

    const { useGenerationStore } = await import("./generationStore");
    const isGenerating = useGenerationStore.getState().isGenerating("app_1");
    expect(isGenerating).toBe(true);
  });

  it("prunes stale entries on load (older than 2 min)", async () => {
    const twoMinAgo = Date.now() - 2.5 * 60 * 1000;
    const state = { app_stale: { baselineVersionId: null, addedAt: twoMinAgo } };
    storage._store[SESSION_KEY] = JSON.stringify(state);

    const { useGenerationStore } = await import("./generationStore");
    expect(useGenerationStore.getState().isGenerating("app_stale")).toBe(false);
  });

  it("persists new generation state to sessionStorage", async () => {
    const { useGenerationStore } = await import("./generationStore");
    useGenerationStore.getState().addGenerating("app_new", "ver_base");

    const stored = JSON.parse(storage._store[SESSION_KEY] || "{}");
    expect(stored).toHaveProperty("app_new");
    expect(stored.app_new.baselineVersionId).toBe("ver_base");
  });

  it("removes generation state from sessionStorage", async () => {
    const now = Date.now();
    storage._store[SESSION_KEY] = JSON.stringify({
      app_rm: { baselineVersionId: "ver_1", addedAt: now },
    });

    const { useGenerationStore } = await import("./generationStore");
    expect(useGenerationStore.getState().isGenerating("app_rm")).toBe(true);

    useGenerationStore.getState().removeGenerating("app_rm");
    expect(useGenerationStore.getState().isGenerating("app_rm")).toBe(false);

    const stored = JSON.parse(storage._store[SESSION_KEY] || "{}");
    expect(stored).not.toHaveProperty("app_rm");
  });

  it("reconcileFromServer clears generation when latest_version_id changes", async () => {
    const now = Date.now();
    storage._store[SESSION_KEY] = JSON.stringify({
      app_rec: { baselineVersionId: "ver_old", addedAt: now },
    });

    const { useGenerationStore } = await import("./generationStore");
    expect(useGenerationStore.getState().isGenerating("app_rec")).toBe(true);

    // Simulate server returning a new version (generation completed)
    useGenerationStore.getState().reconcileFromServer([
      { application_id: "app_rec", latest_version_id: "ver_new" },
    ]);
    expect(useGenerationStore.getState().isGenerating("app_rec")).toBe(false);
  });

  it("reconcileFromServer keeps generation when version unchanged", async () => {
    const now = Date.now();
    storage._store[SESSION_KEY] = JSON.stringify({
      app_keep: { baselineVersionId: "ver_same", addedAt: now },
    });

    const { useGenerationStore } = await import("./generationStore");

    useGenerationStore.getState().reconcileFromServer([
      { application_id: "app_keep", latest_version_id: "ver_same" },
    ]);
    expect(useGenerationStore.getState().isGenerating("app_keep")).toBe(true);
  });

  it("handles corrupt sessionStorage gracefully", async () => {
    storage._store[SESSION_KEY] = "not-valid-json{{{";

    const { useGenerationStore } = await import("./generationStore");
    // Should not throw, should start with empty state
    expect(useGenerationStore.getState().count()).toBe(0);
  });

  it("cleans up old v2 key on load", async () => {
    storage._store["resumeforge-generations-v2"] = "old-data";

    const { useGenerationStore } = await import("./generationStore");
    expect(storage.removeItem).toHaveBeenCalledWith("resumeforge-generations-v2");
  });
});
