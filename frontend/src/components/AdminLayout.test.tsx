import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AdminLayout from "./AdminLayout";

const mockNavigate = vi.fn();

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

vi.mock("../api/adminClient", () => ({
  clearToken: vi.fn(),
}));

import { clearToken } from "../api/adminClient";

describe("AdminLayout", () => {
  it("renders sidebar title", () => {
    render(
      <MemoryRouter>
        <AdminLayout />
      </MemoryRouter>,
    );
    expect(screen.getByText("Insomnia Admin")).toBeInTheDocument();
  });

  it("renders all navigation items", () => {
    render(
      <MemoryRouter>
        <AdminLayout />
      </MemoryRouter>,
    );
    expect(screen.getByText("Главная")).toBeInTheDocument();
    expect(screen.getByText("Отзывы")).toBeInTheDocument();
    expect(screen.getByText("Батчи")).toBeInTheDocument();
    expect(screen.getByText("Статистика")).toBeInTheDocument();
    expect(screen.getByText("Метрики")).toBeInTheDocument();
    expect(screen.getByText("Темы")).toBeInTheDocument();
    expect(screen.getByText("Вопросы")).toBeInTheDocument();
    expect(screen.getByText("Загрузить CSV")).toBeInTheDocument();
  });

  it("renders logout button", () => {
    render(
      <MemoryRouter>
        <AdminLayout />
      </MemoryRouter>,
    );
    expect(screen.getByText("Выйти")).toBeInTheDocument();
  });

  it("calls clearToken and navigates on logout", () => {
    render(
      <MemoryRouter>
        <AdminLayout />
      </MemoryRouter>,
    );
    fireEvent.click(screen.getByText("Выйти"));
    expect(clearToken).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith("/admin/login");
  });
});
