import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import AdminDashboard from "./DashboardPage";

const mockNavigate = vi.fn();

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

const renderPage = () =>
  render(
    <BrowserRouter>
      <AdminDashboard />
    </BrowserRouter>,
  );

describe("AdminDashboard", () => {
  it("renders title and all 7 cards", () => {
    renderPage();
    expect(screen.getByText("Панель администратора")).toBeInTheDocument();
    expect(screen.getByText("Отзывы")).toBeInTheDocument();
    expect(screen.getByText("Батчи")).toBeInTheDocument();
    expect(screen.getByText("Статистика")).toBeInTheDocument();
    expect(screen.getByText("Метрики")).toBeInTheDocument();
    expect(screen.getByText("Темы")).toBeInTheDocument();
    expect(screen.getByText("Вопросы")).toBeInTheDocument();
    expect(screen.getByText("Загрузить CSV")).toBeInTheDocument();
  });

  it("navigates on card click", () => {
    renderPage();
    fireEvent.click(screen.getByText("Отзывы"));
    expect(mockNavigate).toHaveBeenCalledWith("/admin/feedbacks");
  });
});
