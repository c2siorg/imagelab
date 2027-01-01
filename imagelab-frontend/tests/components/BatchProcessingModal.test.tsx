/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import BatchProcessingModal from "../../src/components/BatchProcessingModal";
import { createBatchJob, getBatchJobStatus } from "../../src/api/batch";
import type { BatchJobSummary } from "../../src/types/batch";

vi.mock("../../src/api/batch", () => ({
  cancelBatchJob: vi.fn(),
  createBatchJob: vi.fn(),
  getBatchJobStatus: vi.fn(),
  getBatchJobDownloadUrl: vi.fn(),
}));

const processing: BatchJobSummary = {
  job_id: "job-1",
  status: "processing",
  total_files: 1,
  processed_files: 0,
  success_count: 0,
  failure_count: 0,
  created_at: 1,
  updated_at: 1,
  duration_seconds: 0,
  results: [],
};

async function startBatch(onClose = vi.fn()) {
  const view = render(<BatchProcessingModal graph={{ nodes: [], edges: [] }} onClose={onClose} />);
  const input = view.container.querySelector('input[type="file"]')!;
  fireEvent.change(input, {
    target: { files: [new File(["image"], "sample.png", { type: "image/png" })] },
  });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: /^Process 1 / }));
  });
  return view;
}

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe("BatchProcessingModal status polling", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.resetAllMocks();
    vi.mocked(createBatchJob).mockResolvedValue({
      job_id: "job-1",
      status: "pending",
      total_files: 1,
    });
  });

  afterEach(() => {
    cleanup();
    vi.useRealTimers();
  });

  it("recovers from a failed status request and shows the completed job", async () => {
    vi.mocked(getBatchJobStatus)
      .mockResolvedValueOnce(processing)
      .mockRejectedValueOnce(new Error("Failed to fetch job status: 503"))
      .mockResolvedValueOnce({
        ...processing,
        status: "completed",
        processed_files: 1,
        success_count: 1,
      });
    await startBatch();
    await advance(1000);
    expect(screen.getByText(/Failed to fetch job status: 503/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Close" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
    await advance(1000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(3);
    expect(screen.queryByText(/Failed to fetch job status: 503/)).toBeNull();
    expect(screen.getByText("Batch Run Completed Successfully")).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "Download ZIP" }) as HTMLButtonElement).disabled,
    ).toBe(false);
    await advance(10000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(3);
  });

  it("shows a failed job without a download when the results ZIP was not created", async () => {
    vi.mocked(getBatchJobStatus).mockResolvedValue({
      ...processing,
      status: "failed",
      processed_files: 1,
      success_count: 1,
      error: "Failed to create the results ZIP: No space left on device",
    });
    await startBatch();
    expect(screen.getByText("Batch Run Failed")).toBeTruthy();
    expect(screen.getByText(/Failed to create the results ZIP/)).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "Download ZIP" }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it("keeps the download available when every file in the batch failed", async () => {
    vi.mocked(getBatchJobStatus).mockResolvedValue({
      ...processing,
      status: "failed",
      processed_files: 1,
      failure_count: 1,
      error: null,
    });
    await startBatch();
    expect(screen.getByText("Batch Run Completed with Failures")).toBeTruthy();
    expect(
      (screen.getByRole("button", { name: "Download ZIP" }) as HTMLButtonElement).disabled,
    ).toBe(false);
  });

  it("backs off repeated failures and stops retrying when closed", async () => {
    vi.mocked(getBatchJobStatus).mockRejectedValue(new Error("Status unavailable"));
    const onClose = vi.fn();
    const view = await startBatch(onClose);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(1);
    await advance(1000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(2);
    await advance(2000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(3);
    await advance(4000);
    await advance(8000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(5);
    await advance(9999);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(5);
    await advance(1);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(6);
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledOnce();
    view.unmount();
    await advance(20000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(6);
  });

  it("does not schedule another poll when a pending request resolves after unmount", async () => {
    let resolveStatus!: (value: BatchJobSummary) => void;
    vi.mocked(getBatchJobStatus).mockReturnValue(
      new Promise<BatchJobSummary>((resolve) => {
        resolveStatus = resolve;
      }),
    );
    const view = await startBatch();
    view.unmount();
    await act(async () => {
      resolveStatus(processing);
    });
    await advance(20000);
    expect(getBatchJobStatus).toHaveBeenCalledTimes(1);
  });
});
