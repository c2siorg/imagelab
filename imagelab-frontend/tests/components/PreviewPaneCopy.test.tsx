/**
 * @vitest-environment jsdom
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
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
    cleanup();
  });

  it("disables Copy button when no processed image is present", () => {
    render(<PreviewPane />);
    const copyBtn = screen.getByRole("button", { name: /Copy Processed Image to Clipboard/i });
    expect((copyBtn as HTMLButtonElement).disabled).toBe(true);
  });

  it("copies processed PNG image to clipboard when clicked", async () => {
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
    expect(mockClipboardItem).toHaveBeenCalledWith({ "image/png": expect.any(Blob) });
  });
});
