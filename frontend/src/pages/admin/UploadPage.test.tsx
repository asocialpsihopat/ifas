import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import AdminUploadPage from "./UploadPage";

const mockUploadCsv = vi.fn();

vi.mock("../../api/adminClient", () => ({
  uploadCsv: (...args: unknown[]) => mockUploadCsv(...args),
}));

describe("AdminUploadPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders upload form", () => {
    render(<AdminUploadPage />);
    expect(screen.getByText("Загрузка CSV")).toBeInTheDocument();
    expect(screen.getByText("Загрузить и обработать")).toBeInTheDocument();
  });

  it("disables upload button when no file selected", () => {
    render(<AdminUploadPage />);
    expect(
      screen.getByRole("button", { name: "Загрузить и обработать" }),
    ).toBeDisabled();
  });

  it("shows success message after upload", async () => {
    mockUploadCsv.mockResolvedValue({ success: true });

    const { container } = render(<AdminUploadPage />);

    const fileInput = container.querySelector('input[type="file"]')!;
    const file = new File(["test"], "test.csv", { type: "text/csv" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    fireEvent.click(
      screen.getByRole("button", { name: "Загрузить и обработать" }),
    );

    await waitFor(() => {
      expect(
        screen.getByText(/CSV-файл "test.csv" отправлен/),
      ).toBeInTheDocument();
    });
  });

  it("shows error message on upload failure", async () => {
    mockUploadCsv.mockRejectedValue(new Error("Upload failed: 500"));

    const { container } = render(<AdminUploadPage />);

    const fileInput = container.querySelector('input[type="file"]')!;
    const file = new File(["test"], "test.csv", { type: "text/csv" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    fireEvent.click(
      screen.getByRole("button", { name: "Загрузить и обработать" }),
    );

    await waitFor(() => {
      expect(screen.getByText(/Upload failed/)).toBeInTheDocument();
    });
  });
});
