import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import LoginPage from "./LoginPage";

const mockLogin = vi.fn();
const mockNavigate = vi.fn();

vi.mock("../../hooks/useAdminAuth", () => ({
  useAdminAuth: () => ({
    login: mockLogin,
    loggingIn: false,
    error: null,
  }),
}));

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

const renderPage = () =>
  render(
    <BrowserRouter>
      <LoginPage />
    </BrowserRouter>,
  );

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders login form", () => {
    renderPage();
    expect(screen.getByText("Панель администратора")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Введите пароль")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Войти" })).toBeInTheDocument();
  });

  it("disables button when password is empty", () => {
    renderPage();
    expect(screen.getByRole("button", { name: "Войти" })).toBeDisabled();
  });

  it("calls login and navigates on success", async () => {
    mockLogin.mockResolvedValue(true);
    renderPage();

    fireEvent.change(screen.getByPlaceholderText("Введите пароль"), {
      target: { value: "secret" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("secret");
      expect(mockNavigate).toHaveBeenCalledWith("/admin");
    });
  });

  it("does not navigate on failed login", async () => {
    mockLogin.mockResolvedValue(false);
    renderPage();

    fireEvent.change(screen.getByPlaceholderText("Введите пароль"), {
      target: { value: "wrong" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Войти" }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("wrong");
      expect(mockNavigate).not.toHaveBeenCalled();
    });
  });
});
