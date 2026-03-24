import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import ListView from "./ListView";
import type { Application } from "@/types";

vi.mock("@/stores/generationStore", () => ({
  useGenerationStore: vi.fn(),
}));

vi.mock("@tanstack/react-query", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@tanstack/react-query")>();
  return {
    ...actual,
    useIsMutating: vi.fn(() => 0),
  };
});

vi.mock("@/stores/uiStore", () => ({
  useUIStore: () => ({
    listSortBy: "updated" as const,
    setListSortBy: vi.fn(),
  }),
}));

vi.mock("@/hooks/useApplications", () => ({
  useUpdateApplication: () => ({ mutate: vi.fn() }),
  useArchiveApplication: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useDeleteApplication: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

const { useGenerationStore } = await import("@/stores/generationStore");
const { useIsMutating } = await import("@tanstack/react-query");

const baseApp: Application = {
  application_id: "app_1",
  company_name: "Acme",
  role_title: "PM",
  status: "Preparing",
  latest_ats_score: null,
  latest_hr_score: null,
  updated_at: new Date().toISOString(),
  status_updated_at: null,
  created_at: new Date().toISOString(),
  still_active: true,
  is_archived: false,
  jd_text: null,
  dynamic_prompt: null,
  company_profile: null,
  latest_version_id: null,
  sort_order: 0,
};

function renderListView(
  applications: Application[],
  opts?: { isGenerating?: boolean; generatePending?: boolean }
) {
  vi.mocked(useGenerationStore).mockImplementation(
    (fn) => fn({ isGenerating: () => opts?.isGenerating ?? false } as never)
  );
  vi.mocked(useIsMutating).mockReturnValue(opts?.generatePending ? 1 : 0);

  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ListView applications={applications} />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("ListView", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useGenerationStore).mockImplementation(
      (fn) => fn({ isGenerating: () => false } as never)
    );
    vi.mocked(useIsMutating).mockReturnValue(0);
  });

  it("renders application company and role", () => {
    renderListView([baseApp]);
    expect(screen.getByText("Acme")).toBeInTheDocument();
    expect(screen.getByText("PM")).toBeInTheDocument();
  });

  it("shows Processing when generating and no prior version", () => {
    renderListView([baseApp], { isGenerating: true });
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });

  it("shows Regenerating… when generating and has prior version", () => {
    renderListView([{ ...baseApp, latest_version_id: "ver_123" }], {
      isGenerating: true,
    });
    expect(screen.getByText("Regenerating…")).toBeInTheDocument();
  });

  it("shows status Select when idle", () => {
    renderListView([baseApp]);
    expect(screen.getByRole("combobox")).toBeInTheDocument();
    expect(screen.queryByText("Processing")).not.toBeInTheDocument();
    expect(screen.queryByText("Regenerating…")).not.toBeInTheDocument();
  });

  it("shows Processing when generate mutation pending and no prior version", () => {
    renderListView([baseApp], { generatePending: true });
    expect(screen.getByText("Processing")).toBeInTheDocument();
  });
});
