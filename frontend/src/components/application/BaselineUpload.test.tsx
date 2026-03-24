import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import BaselineUpload from "./BaselineUpload";
import { useProfile, useUploadProfileBaseline, useDeleteProfileBaseline } from "@/hooks/useProfile";

const mockUpload = vi.fn();
const mockDelete = vi.fn();

vi.mock("@/hooks/useProfile", () => ({
  useProfile: vi.fn(() => ({ data: undefined, isLoading: false })),
  useUploadProfileBaseline: vi.fn(() => ({
    mutate: mockUpload,
    isPending: false,
  })),
  useDeleteProfileBaseline: vi.fn(() => ({
    mutate: mockDelete,
    isPending: false,
  })),
}));

function renderComponent() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <BaselineUpload />
    </QueryClientProvider>
  );
}

describe("BaselineUpload", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useProfile).mockReturnValue({
      data: undefined,
      isLoading: false,
    } as ReturnType<typeof useProfile>);
  });

  it("renders upload drop zone when no baseline exists", () => {
    renderComponent();
    expect(screen.getByText(/drop your existing resume/i)).toBeTruthy();
    expect(screen.getByText(/accepts .pdf or .docx/i)).toBeTruthy();
  });

  it("renders filename and delete button when baseline exists", async () => {
    vi.mocked(useProfile).mockReturnValue({
      data: {
        profile_id: "p1",
        full_name: "Test",
        baseline_original_filename: "my_resume.pdf",
      } as ReturnType<typeof useProfile>["data"],
      isLoading: false,
    } as ReturnType<typeof useProfile>);

    renderComponent();
    expect(screen.getByText("my_resume.pdf")).toBeTruthy();
  });

  it("calls delete when remove button clicked", async () => {
    vi.mocked(useProfile).mockReturnValue({
      data: {
        profile_id: "p1",
        full_name: "Test",
        baseline_original_filename: "my_resume.pdf",
      } as ReturnType<typeof useProfile>["data"],
      isLoading: false,
    } as ReturnType<typeof useProfile>);

    renderComponent();
    fireEvent.click(screen.getByTitle("Remove baseline"));
    expect(mockDelete).toHaveBeenCalledWith();
  });

  it("does not render when loading", async () => {
    vi.mocked(useProfile).mockReturnValue({
      data: undefined,
      isLoading: true,
    } as ReturnType<typeof useProfile>);

    const { container } = renderComponent();
    expect(container.innerHTML).toBe("");
  });

  it("is disabled when disabled prop is true", () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <BaselineUpload disabled={true} />
      </QueryClientProvider>
    );
    const button = screen.getByText(/drop your existing resume/i).closest("button");
    expect(button?.disabled).toBe(true);
  });
});
