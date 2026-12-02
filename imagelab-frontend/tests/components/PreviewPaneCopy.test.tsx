/**
 * @vitest-environment jsdom
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import PreviewPane from "../../src/components/Preview/PreviewPane";
import { usePipelineStore } from "../../src/store/pipelineStore";

describe("PreviewPane Copy Processed Image", () => {
  const dummyPng =
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";

  beforeEach(() => {
    vi.restoreAllMocks();
    usePipelineStore.setState({
      originalImage: null,
      processedImage: null,
      activeStepImage: null,
      activeStepIndex: null,
      isInspectingStep: false,
      imageFormat: "png",
      error: null,
      errorStep: null,
      timings: null,
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it("disables Copy button when no processed image is present", () => {
    vi.stubGlobal("ClipboardItem", vi.fn());
    Object.defineProperty(navigator, "clipboard", {
      value: { write: vi.fn() },
      configurable: true,
    });
    render(<PreviewPane />);
    const copyBtn = screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i });
    expect((copyBtn as HTMLButtonElement).disabled).toBe(true);
  });

  it("disables Copy button when Clipboard API is unavailable", () => {
    vi.stubGlobal("ClipboardItem", undefined);
    usePipelineStore.setState({
      originalImage: dummyPng,
      processedImage: dummyPng,
      imageFormat: "png",
    });

    render(<PreviewPane />);
    const copyBtn = screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i });
    expect((copyBtn as HTMLButtonElement).disabled).toBe(true);
    expect(copyBtn.getAttribute("title")).toBe(
      "Clipboard image copy is not supported in this browser",
    );
  });

  it("copies processed PNG image to clipboard, shows Copied! feedback, and resets", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const writeMock = vi.fn().mockResolvedValue(undefined);
    const mockClipboardItem = vi.fn();
    vi.stubGlobal("ClipboardItem", mockClipboardItem);
    Object.defineProperty(navigator, "clipboard", {
      value: { write: writeMock },
      configurable: true,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        blob: () => Promise.resolve(new Blob(["png"], { type: "image/png" })),
      }),
    );

    usePipelineStore.setState({
      originalImage: dummyPng,
      processedImage: dummyPng,
      imageFormat: "png",
    });

    render(<PreviewPane />);
    const copyBtn = screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i });
    expect((copyBtn as HTMLButtonElement).disabled).toBe(false);

    fireEvent.click(copyBtn);

    await waitFor(() => {
      expect(writeMock).toHaveBeenCalledTimes(1);
    });
    expect(mockClipboardItem).toHaveBeenCalledWith({ "image/png": expect.any(Promise) });
    expect(screen.getByRole("button", { name: "Copied!" })).toBeTruthy();

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(screen.getByRole("button", { name: "Copy Processed Image to Clipboard" })).toBeTruthy();
  });

  it("converts non-PNG image via canvas before writing to clipboard", async () => {
    const writeMock = vi.fn().mockResolvedValue(undefined);
    const mockClipboardItem = vi.fn();
    vi.stubGlobal("ClipboardItem", mockClipboardItem);
    Object.defineProperty(navigator, "clipboard", {
      value: { write: writeMock },
      configurable: true,
    });

    const jpegBlob = new Blob(["jpeg"], { type: "image/jpeg" });
    const convertedPngBlob = new Blob(["png"], { type: "image/png" });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        blob: () => Promise.resolve(jpegBlob),
      }),
    );

    const closeMock = vi.fn();
    vi.stubGlobal(
      "createImageBitmap",
      vi.fn().mockResolvedValue({ width: 10, height: 10, close: closeMock }),
    );
    const drawImageMock = vi.fn();
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      drawImage: drawImageMock,
    } as unknown as CanvasRenderingContext2D);
    vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((cb) =>
      cb(convertedPngBlob),
    );

    usePipelineStore.setState({
      originalImage: dummyPng,
      processedImage: dummyPng,
      imageFormat: "jpeg",
    });

    render(<PreviewPane />);
    fireEvent.click(screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i }));

    await waitFor(() => {
      expect(writeMock).toHaveBeenCalledTimes(1);
    });
    const arg = mockClipboardItem.mock.calls[0][0] as { "image/png": Promise<Blob> };
    const resolvedBlob = await arg["image/png"];
    expect(drawImageMock).toHaveBeenCalled();
    expect(closeMock).toHaveBeenCalled();
    expect(resolvedBlob).toBe(convertedPngBlob);
  });

  it("shows error feedback when clipboard write fails", async () => {
    const writeMock = vi.fn().mockRejectedValue(new Error("Permission denied"));
    vi.stubGlobal("ClipboardItem", vi.fn());
    Object.defineProperty(navigator, "clipboard", {
      value: { write: writeMock },
      configurable: true,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        blob: () => Promise.resolve(new Blob(["png"], { type: "image/png" })),
      }),
    );
    vi.spyOn(console, "error").mockImplementation(() => {});

    usePipelineStore.setState({
      originalImage: dummyPng,
      processedImage: dummyPng,
      imageFormat: "png",
    });

    render(<PreviewPane />);
    fireEvent.click(screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Copy failed" })).toBeTruthy();
    });
  });
});
