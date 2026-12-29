// @vitest-environment jsdom
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import ExecutionHistoryModal from "../../src/components/ExecutionHistoryModal";
import * as pipelineApi from "../../src/api/pipeline";

vi.mock("../../src/api/pipeline", async () => {
  const actual =
    await vi.importActual<typeof import("../../src/api/pipeline")>("../../src/api/pipeline");
  return {
    ...actual,
    fetchExecutionHistory: vi.fn(),
    deleteExecutionRecord: vi.fn(),
  };
});

describe("ExecutionHistoryModal", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders fetched execution records and supports status filtering", async () => {
    const fetchMock = vi.mocked(pipelineApi.fetchExecutionHistory);
    fetchMock.mockResolvedValue({
      total: 2,
      limit: 30,
      offset: 0,
      items: [
        {
          execution_id: "exec-11112222",
          success: true,
          error: null,
          step: null,
          error_block_id: null,
          image_format: "png",
          duration_ms: 42.5,
          created_at: "2026-12-29T10:00:00Z",
        },
        {
          execution_id: "exec-33334444",
          success: false,
          error: "Invalid kernel size",
          step: 2,
          error_block_id: "blk-9",
          image_format: "jpeg",
          duration_ms: 12.1,
          created_at: "2026-12-29T09:55:00Z",
        },
      ],
    });

    render(<ExecutionHistoryModal onClose={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText("exec-111")).toBeTruthy();
      expect(screen.getByText("Step 2: Invalid kernel size")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "failed" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        { limit: 30, offset: 0, success: false },
        expect.any(AbortSignal),
      );
    });
  });

  it("deletes an execution record when delete is clicked", async () => {
    const fetchMock = vi.mocked(pipelineApi.fetchExecutionHistory);
    const deleteMock = vi.mocked(pipelineApi.deleteExecutionRecord);
    fetchMock.mockResolvedValue({
      total: 1,
      limit: 30,
      offset: 0,
      items: [
        {
          execution_id: "exec-delete-1",
          success: true,
          error: null,
          step: null,
          error_block_id: null,
          image_format: "png",
          duration_ms: 10.0,
          created_at: "2026-12-29T10:00:00Z",
        },
      ],
    });
    deleteMock.mockResolvedValue(undefined);

    render(<ExecutionHistoryModal onClose={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText("exec-del")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Delete execution exec-delete-1" }));

    await waitFor(() => {
      expect(deleteMock).toHaveBeenCalledWith("exec-delete-1");
      expect(screen.queryByText("exec-del")).toBeNull();
    });
  });
});
