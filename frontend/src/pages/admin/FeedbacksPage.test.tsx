import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import AdminFeedbacksPage from "./FeedbacksPage";

const mockGetFeedbacks = vi.fn();

vi.mock("../../api/adminClient", () => ({
  getFeedbacks: (...args: unknown[]) => mockGetFeedbacks(...args),
}));

const renderPage = () =>
  render(
    <BrowserRouter>
      <AdminFeedbacksPage />
    </BrowserRouter>,
  );

describe("AdminFeedbacksPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows loading state initially", () => {
    mockGetFeedbacks.mockReturnValue(new Promise(() => {}));
    renderPage();
    expect(screen.getByText("Загрузка...")).toBeInTheDocument();
  });

  it("renders feedbacks table", async () => {
    mockGetFeedbacks.mockResolvedValue({
      items: [
        {
          id: 1,
          year: 2025,
          overall_sentiment: 0.75,
          processing_stage: "completed",
          chunks_count: 3,
          batch_id: 10,
        },
        {
          id: 2,
          year: 2024,
          overall_sentiment: -0.2,
          processing_stage: "stage1",
          chunks_count: 1,
          batch_id: null,
        },
      ],
      pagination: { total: 2, total_pages: 1, page: 1, per_page: 100 },
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getAllByText("1").length).toBeGreaterThanOrEqual(1);
      expect(screen.getByText("2")).toBeInTheDocument();
    });

    expect(screen.getByText("0.75")).toBeInTheDocument();
    expect(screen.getByText("-0.20")).toBeInTheDocument();
    expect(screen.getByText("completed")).toBeInTheDocument();
    expect(screen.getByText("stage1")).toBeInTheDocument();
  });

  it("shows total count", async () => {
    mockGetFeedbacks.mockResolvedValue({
      items: [],
      pagination: { total: 42, total_pages: 1, page: 1, per_page: 100 },
    });

    renderPage();

    await waitFor(() => {
      expect(screen.getByText("Всего: 42")).toBeInTheDocument();
    });
  });
});
