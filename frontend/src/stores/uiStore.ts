import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";

export type KanbanSortBy = "manual" | "company" | "ats" | "hr" | "updated";
export type ListSortBy = "company" | "role" | "status" | "ats" | "hr" | "updated";

interface UIState {
  sidebarCollapsed: boolean;
  toggleSidebar: () => void;
  dashboardView: "kanban" | "list";
  setDashboardView: (view: "kanban" | "list") => void;
  kanbanSortBy: KanbanSortBy;
  setKanbanSortBy: (sort: KanbanSortBy) => void;
  listSortBy: ListSortBy;
  setListSortBy: (sort: ListSortBy) => void;
  showArchived: boolean;
  setShowArchived: (show: boolean) => void;
  activeWorkspaceTab:
    | "checker"
    | "consistency"
    | "as_is"
    | "hr-report"
    | "address-gaps";
  setActiveWorkspaceTab: (tab: UIState["activeWorkspaceTab"]) => void;
  onboardingStep: number;
  setOnboardingStep: (step: number) => void;
}

export const useUIStore = create<UIState>()(
  persist(
    (set) => ({
      sidebarCollapsed: false,
      toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
      dashboardView: "kanban",
      setDashboardView: (view) => set({ dashboardView: view }),
      kanbanSortBy: "manual",
      setKanbanSortBy: (sort) => set({ kanbanSortBy: sort }),
      listSortBy: "updated",
      setListSortBy: (sort) => set({ listSortBy: sort }),
      showArchived: false,
      setShowArchived: (show) => set({ showArchived: show }),
      activeWorkspaceTab: "checker",
      setActiveWorkspaceTab: (tab) => set({ activeWorkspaceTab: tab }),
      onboardingStep: 0,
      setOnboardingStep: (step) => set({ onboardingStep: step }),
    }),
    {
      name: "resumeforge-dashboard-ui",
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({
        dashboardView: s.dashboardView,
        kanbanSortBy: s.kanbanSortBy,
        listSortBy: s.listSortBy,
        showArchived: s.showArchived,
      }),
    }
  )
);
