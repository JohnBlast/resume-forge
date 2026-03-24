import { create } from "zustand";
import type { SelectedBullet, CompetencyCategory, VersionDetail } from "@/types";

interface EditorState {
  /** True when local edits differ from last server load / save for the current version. */
  isDirty: boolean;
  summaryText: string;
  /** @param opts.sync - when true (TipTap/server sync), does not mark dirty */
  setSummaryText: (text: string, opts?: { sync?: boolean }) => void;
  bullets: SelectedBullet[];
  setBullets: (bullets: SelectedBullet[]) => void;
  updateBullet: (id: string, updates: Partial<SelectedBullet>) => void;
  competencies: CompetencyCategory[];
  setCompetencies: (cats: CompetencyCategory[]) => void;
  updateCompetency: (category: string, updates: Partial<CompetencyCategory>) => void;
  /** Replace editor state from API; clears dirty. */
  hydrateFromVersion: (version: VersionDetail) => void;
}

export const useEditorStore = create<EditorState>((set) => ({
  isDirty: false,
  summaryText: "",
  setSummaryText: (text, opts) =>
    set({
      summaryText: text,
      isDirty: opts?.sync ? false : true,
    }),
  bullets: [],
  setBullets: (bullets) => set({ bullets, isDirty: true }),
  updateBullet: (id, updates) =>
    set((s) => ({
      bullets: s.bullets.map((b) =>
        b.selected_bullet_id === id ? { ...b, ...updates } : b
      ),
      isDirty: true,
    })),
  competencies: [],
  setCompetencies: (cats) => set({ competencies: cats, isDirty: true }),
  updateCompetency: (category, updates) =>
    set((s) => ({
      competencies: s.competencies.map((c) =>
        c.category === category ? { ...c, ...updates } : c
      ),
      isDirty: true,
    })),
  hydrateFromVersion: (version) =>
    set({
      summaryText: version.summary_text ?? "",
      bullets: version.selected_bullets ?? [],
      competencies: version.competencies ?? [],
      isDirty: false,
    }),
}));
