/**
 * @vitest-environment jsdom
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import ImageAnalysisPanel from "../../src/components/ImageAnalysisPanel";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as pipelineApi from "../../src/api/pipeline";

describe("ImageAnalysisPanel Quality Metrics", () => {
  const baseAnalysis = {
    width: 10,
    height: 10,
    channels: 3,
    min: 0,
    max: 255,
    mean: [128, 128, 128],
    std: [10, 10, 10],
  };
  const baseHistogram = {
    r: new Array(256).fill(0),
    g: new Array(256).fill(0),
    b: new Array(256).fill(0),
  };

  beforeEach(() => {
    vi.restoreAllMocks();
    usePipelineStore.setState({
      originalImage: "orig_base64_img",
      stepResults: [
        { step_index: 0, operator_type: "blurring_applyblur", success: true, duration_ms: 5 },
      ],
      activeStepBlockId: "b1",
      activeStepIndex: 0,
      activeStepImage: "step1_img",
      activeStepAnalysis: baseAnalysis,
      activeStepHistogram: baseHistogram,
      isInspectingStep: false,
      workspaceDirty: false,
    });
  });

  afterEach(() => {
    cleanup();
  });

  it("discards out-of-order stale metrics when selection changes", async () => {
    let resolveFirst!: (val: pipelineApi.QualityMetricsResponse) => void;
    let resolveSecond!: (val: pipelineApi.QualityMetricsResponse) => void;

    vi.spyOn(pipelineApi, "fetchQualityMetrics")
      .mockImplementationOnce(
        () =>
          new Promise((res) => {
            resolveFirst = res;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise((res) => {
            resolveSecond = res;
          }),
      );

    render(<ImageAnalysisPanel />);

    // Switch to second step before first resolves
    await act(async () => {
      usePipelineStore.setState({
        activeStepIndex: 1,
        activeStepImage: "step2_img",
      });
    });

    // Resolve second (newer) first
    await act(async () => {
      resolveSecond({ mse: 12.34, mae: 2.0, psnr: 37.22, ssim: 0.9876 });
    });
    expect(screen.getByText("MSE: 12.34")).toBeTruthy();

    // Resolve first (stale) afterwards — should NOT overwrite
    await act(async () => {
      resolveFirst({ mse: 99.99, mae: 9.0, psnr: 10.0, ssim: 0.1111 });
    });
    expect(screen.getByText("MSE: 12.34")).toBeTruthy();
    expect(screen.queryByText("MSE: 99.99")).toBeNull();
  });

  it("hides metrics cleanly when size mismatch or error occurs", async () => {
    vi.spyOn(pipelineApi, "fetchQualityMetrics").mockRejectedValueOnce(
      new Error("Quality metrics failed with status 400"),
    );

    await act(async () => {
      render(<ImageAnalysisPanel />);
    });

    expect(screen.queryByText(/MSE:/)).toBeNull();
  });
});
