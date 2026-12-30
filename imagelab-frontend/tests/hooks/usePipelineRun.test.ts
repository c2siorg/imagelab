/**
 * @vitest-environment jsdom
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { usePipelineRun } from "../../src/hooks/usePipelineRun";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as pipelineApi from "../../src/api/pipeline";
import * as usePipelineMod from "../../src/hooks/usePipeline";
import * as validateMod from "../../src/utils/validatePipelineGraph";

describe("usePipelineRun AbortController & stale-response guard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    usePipelineStore.setState({
      originalImage: "base64img",
      processedImage: null,
      imageFormat: "png",
      error: null,
      isExecuting: false,
      timings: null,
    });
    vi.spyOn(usePipelineMod, "extractExecutableGraph").mockReturnValue({
      nodes: [{ id: "n1", type: "conversions_grayimage", params: {} }],
      edges: [],
    });
    vi.spyOn(validateMod, "validatePipelineGraph").mockReturnValue({
      valid: true,
      warnings: [],
      hasReadImage: true,
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("aborts the previous in-flight request and ignores stale responses", async () => {
    const signals: AbortSignal[] = [];
    let resolveFirst!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;
    let resolveSecond!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;

    vi.spyOn(pipelineApi, "executePipeline")
      .mockImplementationOnce((_req, signal) => {
        if (signal) signals.push(signal);
        return new Promise((res) => {
          resolveFirst = res;
        });
      })
      .mockImplementationOnce((_req, signal) => {
        if (signal) signals.push(signal);
        return new Promise((res) => {
          resolveSecond = res;
        });
      });

    const mockWorkspace = {} as Parameters<typeof usePipelineRun>[0];
    const { result } = renderHook(() => usePipelineRun(mockWorkspace));

    await act(async () => {
      void result.current.run();
      void result.current.run();
    });

    expect(signals).toHaveLength(2);
    expect(signals[0].aborted).toBe(true);
    expect(signals[1].aborted).toBe(false);

    // Resolve second (newer) request first
    await act(async () => {
      resolveSecond({
        success: true,
        image: "newer_image",
        execution_id: "exec-2",
        step_results: [],
      });
    });
    expect(usePipelineStore.getState().processedImage).toBe("newer_image");

    // Resolve first (stale) request afterwards — should be ignored
    await act(async () => {
      resolveFirst({
        success: true,
        image: "stale_image",
        execution_id: "exec-1",
        step_results: [],
      });
    });
    expect(usePipelineStore.getState().processedImage).toBe("newer_image");
  });

  it("shares abort and stale-response guard across separate hook mounts", async () => {
    const signals: AbortSignal[] = [];
    let resolveFromPane!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;
    let resolveFromToolbar!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;

    vi.spyOn(pipelineApi, "executePipeline")
      .mockImplementationOnce((_req, signal) => {
        if (signal) signals.push(signal);
        return new Promise((res) => {
          resolveFromPane = res;
        });
      })
      .mockImplementationOnce((_req, signal) => {
        if (signal) signals.push(signal);
        return new Promise((res) => {
          resolveFromToolbar = res;
        });
      });

    const mockWorkspace = {} as Parameters<typeof usePipelineRun>[0];
    const stepPaneHook = renderHook(() => usePipelineRun(mockWorkspace));
    const toolbarHook = renderHook(() => usePipelineRun(mockWorkspace));

    await act(async () => {
      void stepPaneHook.result.current.run();
      void toolbarHook.result.current.run();
    });

    expect(signals).toHaveLength(2);
    expect(signals[0].aborted).toBe(true);
    expect(signals[1].aborted).toBe(false);

    await act(async () => {
      resolveFromToolbar({
        success: true,
        image: "toolbar_image",
        execution_id: "exec-toolbar",
        step_results: [],
      });
    });
    expect(usePipelineStore.getState().processedImage).toBe("toolbar_image");

    await act(async () => {
      resolveFromPane({
        success: true,
        image: "pane_stale_image",
        execution_id: "exec-pane",
        step_results: [],
      });
    });
    expect(usePipelineStore.getState().processedImage).toBe("toolbar_image");
  });

  it("ignores AbortError without setting error and keeps isExecuting true while newer run is pending", async () => {
    let rejectFirst!: (err: unknown) => void;
    let resolveSecond!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;

    vi.spyOn(pipelineApi, "executePipeline")
      .mockImplementationOnce(
        () =>
          new Promise((_res, rej) => {
            rejectFirst = rej;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise((res) => {
            resolveSecond = res;
          }),
      );

    const mockWorkspace = {} as Parameters<typeof usePipelineRun>[0];
    const { result } = renderHook(() => usePipelineRun(mockWorkspace));

    await act(async () => {
      void result.current.run();
      void result.current.run();
    });

    await act(async () => {
      rejectFirst(new DOMException("Aborted", "AbortError"));
    });

    expect(usePipelineStore.getState().error).toBeNull();
    expect(usePipelineStore.getState().isExecuting).toBe(true);

    await act(async () => {
      resolveSecond({
        success: true,
        image: "second_image",
        execution_id: "exec-2",
        step_results: [],
      });
    });

    expect(usePipelineStore.getState().isExecuting).toBe(false);
    expect(usePipelineStore.getState().processedImage).toBe("second_image");
  });

  it("resets isExecuting and ignores late response when image is replaced or cleared mid-run", async () => {
    let resolveInFlight!: (val: Awaited<ReturnType<typeof pipelineApi.executePipeline>>) => void;

    vi.spyOn(pipelineApi, "executePipeline").mockImplementationOnce(
      () =>
        new Promise((res) => {
          resolveInFlight = res;
        }),
    );

    const mockWorkspace = {} as Parameters<typeof usePipelineRun>[0];
    const { result } = renderHook(() => usePipelineRun(mockWorkspace));

    await act(async () => {
      void result.current.run();
    });
    expect(usePipelineStore.getState().isExecuting).toBe(true);

    act(() => {
      usePipelineStore.getState().setOriginalImage("new_base64", "image/png", "new.png");
    });
    expect(usePipelineStore.getState().isExecuting).toBe(false);

    await act(async () => {
      resolveInFlight({
        success: true,
        image: "stale_image",
        execution_id: "exec-stale",
        step_results: [],
      });
    });

    expect(usePipelineStore.getState().processedImage).toBeNull();
    expect(usePipelineStore.getState().isExecuting).toBe(false);
  });
});
