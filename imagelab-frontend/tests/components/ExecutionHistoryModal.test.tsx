// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ExecutionHistoryModal from "../../src/components/ExecutionHistoryModal";
import * as pipelineApi from "../../src/api/pipeline";

vi.mock("../../src/api/pipeline", async () => {
  const actual =
    await vi.importActual<typeof import("../../src/api/pipeline")>("../../src/api/pipeline");
  return {
    ...actual,
    fetchExecutionHistory: vi.fn(),
    fetchExecutionDetail: vi.fn(),
    deleteExecutionRecord: vi.fn(),
    clearExecutionHistory: vi.fn(),
  };
});

describe("ExecutionHistoryModal", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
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

  it("loads execution details when a row is expanded", async () => {
    const fetchMock = vi.mocked(pipelineApi.fetchExecutionHistory);
    const detailMock = vi.mocked(pipelineApi.fetchExecutionDetail);
    fetchMock.mockResolvedValue({
      total: 1,
      limit: 30,
      offset: 0,
      items: [
        {
          execution_id: "exec-detail-1",
          success: true,
          error: null,
          step: null,
          error_block_id: null,
          image_format: "png",
          duration_ms: 18.2,
          created_at: "2026-12-29T10:00:00Z",
        },
      ],
    });
    detailMock.mockResolvedValue({
      execution_id: "exec-detail-1",
      success: true,
      error: null,
      step: null,
      error_block_id: null,
      image_format: "png",
      duration_ms: 18.2,
      created_at: "2026-12-29T10:00:00Z",
      request: { pipeline: [{ type: "imageconversions_grayimage" }] },
      timings: {
        total_ms: 18.2,
        steps: [{ step: 1, operator_type: "imageconversions_grayimage", duration_ms: 18.2 }],
      },
      step_results: [],
    });

    render(<ExecutionHistoryModal onClose={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByText("exec-det")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Inspect execution exec-detail-1" }));
    await waitFor(() => {
      expect(detailMock).toHaveBeenCalledWith("exec-detail-1", expect.any(AbortSignal));
      expect(screen.getByText("imageconversions_grayimage")).toBeTruthy();
      expect(screen.getByText("Step Timings (1)")).toBeTruthy();
    });
  });

  it("supports Load more pagination without duplicating records", async () => {
    const fetchMock = vi.mocked(pipelineApi.fetchExecutionHistory);
    fetchMock
      .mockResolvedValueOnce({
        total: 2,
        limit: 30,
        offset: 0,
        items: [
          {
            execution_id: "exec-page-1",
            success: true,
            error: null,
            step: null,
            error_block_id: null,
            image_format: "png",
            duration_ms: 11.0,
            created_at: "2026-12-29T10:00:00Z",
          },
        ],
      })
      .mockResolvedValueOnce({
        total: 2,
        limit: 30,
        offset: 1,
        items: [
          {
            execution_id: "exec-page-2",
            success: true,
            error: null,
            step: null,
            error_block_id: null,
            image_format: "png",
            duration_ms: 15.0,
            created_at: "2026-12-29T09:50:00Z",
          },
        ],
      });

    render(<ExecutionHistoryModal onClose={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /Load more \(1 remaining\)/ })).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /Load more \(1 remaining\)/ }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        { limit: 30, offset: 1, success: null },
        expect.any(AbortSignal),
      );
      expect(screen.getByText("15.0 ms")).toBeTruthy();
      expect(screen.queryByRole("button", { name: /Load more/ })).toBeNull();
    });
  });

  it("clears history after confirmation", async () => {
    const fetchMock = vi.mocked(pipelineApi.fetchExecutionHistory);
    const clearMock = vi.mocked(pipelineApi.clearExecutionHistory);
    fetchMock.mockResolvedValue({
      total: 1,
      limit: 30,
      offset: 0,
      items: [
        {
          execution_id: "exec-clear-1",
          success: true,
          error: null,
          step: null,
          error_block_id: null,
          image_format: "png",
          duration_ms: 9.0,
          created_at: "2026-12-29T10:00:00Z",
        },
      ],
    });
    clearMock.mockResolvedValue({ deleted: 1 });

    render(<ExecutionHistoryModal onClose={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByText("exec-cle")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: "Clear all" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toBeTruthy();
    const buttons = dialog.querySelectorAll("button");
    const confirmBtn = Array.from(buttons).find((b) => b.textContent === "Clear all");
    expect(confirmBtn).toBeTruthy();
    fireEvent.click(confirmBtn!);

    await waitFor(() => {
      expect(clearMock).toHaveBeenCalledWith(null);
      expect(screen.getByText("No execution records found.")).toBeTruthy();
    });
  });
});
