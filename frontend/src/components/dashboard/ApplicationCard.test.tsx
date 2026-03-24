import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ApplicationCard from "./ApplicationCard";
import type { Application } from "@/types";

vi.mock("@/stores/generationStore", () => ({
  useGenerationStore: vi.fn(),
}));

vi.mock("@/stores/operationStore", () => ({
  useOperationStore: vi.fn(),
}));

vi.mock("@tanstack/react-query", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-query")>();
  return {
    ...actual,
    useIsMutating: vi.fn(() => 0),
  };
});

vi.mock("@/hooks/useApplications", () => ({
  useArchiveApplication: () => ({ mutateAsync: vi.fn() }),
  useDeleteApplication: () => ({ mutateAsync: vi.fn() }),
}));

const { useGenerationStore } = await import("@/stores/generationStore");
const { useOperationStore } = await import("@/stores/operationStore");
const { useIsMutating } = await import("@tanstack/react-query");

const baseApp: Pick<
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
> = {
  application_id: "app_1",
  company_name: "Acme",
  role_title: "PM",
  status: "Preparing",
  latest_ats_score: null,
  latest_hr_score: null,
  updated_at: new Date().toISOString(),
  status_updated_at: null,
  still_active: true,
  is_archived: false,
  jd_text: null,
  dynamic_prompt: null,
  company_profile: null,
  latest_version_id: null,
};

function renderCard(
  application: typeof baseApp,
  opts?: { isGenerating?: boolean; isOperationInProgress?: boolean; generateMutationPending?: boolean }
) {
  vi.mocked(useGenerationStore).mockImplementation(
    (fn) => fn({ isGenerating: () => opts?.isGenerating ?? false } as never)
  );
  vi.mocked(useOperationStore).mockImplementation(
    (fn) => fn({ isAnyInProgress: () => opts?.isOperationInProgress ?? false } as never)
  );
  vi.mocked(useIsMutating).mockReturnValue(opts?.generateMutationPending ? 1 : 0);

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ApplicationCard application={application} />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("ApplicationCard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useGenerationStore).mockImplementation(
      (fn) => fn({ isGenerating: () => false } as never)
    );
    vi.mocked(useOperationStore).mockImplementation(
      (fn) => fn({ isAnyInProgress: () => false } as never)
    );
    vi.mocked(useIsMutating).mockReturnValue(0);
  });

  it("renders company and role", () => {
    renderCard(baseApp);
    expect(screen.getByText("Acme")).toBeInTheDocument();
    expect(screen.getByText("PM")).toBeInTheDocument();
  });

  it("shows Processing when generating and no prior version (first generation)", () => {
    renderCard(
      { ...baseApp, latest_version_id: null },
      { isGenerating: true }
    );
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });

  it("shows Regenerating… when generating and has prior version", () => {
    renderCard(
      { ...baseApp, latest_version_id: "ver_123" },
      { isGenerating: true }
    );
    expect(screen.getByText("Regenerating…")).toBeInTheDocument();
  });

  it("does not show processing badge when idle", () => {
    renderCard(baseApp);
    expect(screen.queryByText("Processing")).not.toBeInTheDocument();
    expect(screen.queryByText("Regenerating…")).not.toBeInTheDocument();
  });

  it("shows Processing when operation in progress and no prior version", () => {
    renderCard(
      { ...baseApp, latest_version_id: null },
      { isOperationInProgress: true }
    );
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });

  it("shows Regenerating… when operation in progress and has prior version", () => {
    renderCard(
      { ...baseApp, latest_version_id: "ver_123" },
      { isOperationInProgress: true }
    );
    expect(screen.getByText("Regenerating…")).toBeInTheDocument();
  });

  it("shows Processing when generate mutation pending and no prior version", () => {
    renderCard(
      { ...baseApp, latest_version_id: null },
      { generateMutationPending: true }
    );
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });

  it("shows Regenerating… when generate mutation pending and has prior version", () => {
    renderCard(
      { ...baseApp, latest_version_id: "ver_123" },
      { generateMutationPending: true }
    );
    expect(screen.getByText("Regenerating…")).toBeInTheDocument();
  });
});
