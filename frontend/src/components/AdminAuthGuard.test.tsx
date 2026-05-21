import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminAuthGuard from "./AdminAuthGuard";

vi.mock("../api/adminClient", () => ({
  isAuthenticated: vi.fn(),
}));

import { isAuthenticated } from "../api/adminClient";

describe("AdminAuthGuard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("redirects to login when not authenticated", () => {
    vi.mocked(isAuthenticated).mockReturnValue(false);
    render(
      <MemoryRouter initialEntries={["/admin"]}>
        <AdminAuthGuard>
          <div>Protected content</div>
        </AdminAuthGuard>
      </MemoryRouter>,
    );
    expect(screen.queryByText("Protected content")).not.toBeInTheDocument();
  });

  it("renders children when authenticated", () => {
    vi.mocked(isAuthenticated).mockReturnValue(true);
    render(
      <MemoryRouter>
        <AdminAuthGuard>
          <div>Protected content</div>
        </AdminAuthGuard>
      </MemoryRouter>,
    );
    expect(screen.getByText("Protected content")).toBeInTheDocument();
  });
});
