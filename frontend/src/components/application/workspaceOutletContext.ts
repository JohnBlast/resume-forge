import type { Application, VersionSummary } from "@/types";

/** Passed from ApplicationWorkspaceLayout to child routes via `<Outlet context />`. */
export type ApplicationWorkspaceOutletContext = {
  app: Application;
  versions: VersionSummary[];
  currentVersionId: string | null;
  setSelectedVersionId: (id: string) => void;
  jdExpanded: boolean;
  setJdExpanded: (v: boolean) => void;
  showLoadingOverlay: boolean;
  handleGenerateSuccess: (versionId: string) => void;
  /** Profile baseline file + app toggle — used for auto comparison + HR UI. */
  hasBaseline: boolean;
  /** Baseline vs tailored comparison job in progress (locks editing when combined with overlay rules). */
  comparisonPending: boolean;
};
