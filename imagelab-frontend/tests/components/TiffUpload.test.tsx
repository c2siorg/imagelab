// @vitest-environment jsdom
import * as Blockly from "blockly";
import { cleanup, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { registerReadImageExtension } from "../../src/blocks/extensions/readImageExtension";
import PreviewPane from "../../src/components/Preview/PreviewPane";
import { useClipboardPaste } from "../../src/hooks/useClipboardPaste";
import { useWorkspaceDrop } from "../../src/hooks/useWorkspaceDrop";
import { usePipelineStore } from "../../src/store/pipelineStore";

const tiff = new File(["tiff"], "photo.tiff", { type: "image/tiff" });

const pickFile = (root: ParentNode) =>
  fireEvent.change(root.querySelector('input[type="file"]')!, { target: { files: [tiff] } });

const pickInPreviewPane = () => {
  // The pane has its own upload button in the shared read-only view
  usePipelineStore.setState({ isReadOnly: true });
  pickFile(render(<PreviewPane />).container);
};

const uploads: [string, () => void][] = [
  ["the preview pane", pickInPreviewPane],
  [
    "the Read Image block",
    () => {
      registerReadImageExtension();
      Blockly.common.defineBlocksWithJsonArray([
        { type: "test_tiff_read", message0: "Read image", extensions: ["read_image_upload"] },
      ]);
      new Blockly.Workspace().newBlock("test_tiff_read");
      pickFile(document.body);
    },
  ],
  [
    "drag and drop",
    () => {
      const dropZone = document.body.appendChild(document.createElement("div"));
      renderHook(() => useWorkspaceDrop({ dropZoneRef: { current: dropZone } }));
      fireEvent.drop(dropZone, { dataTransfer: { files: [tiff] } });
    },
  ],
  [
    "paste",
    () => {
      renderHook(() => useClipboardPaste());
      fireEvent.paste(document.body, {
        clipboardData: { items: [{ type: tiff.type, getAsFile: () => tiff }] },
      });
    },
  ],
];

describe("TIFF upload", () => {
  beforeEach(() => {
    localStorage.clear();
    usePipelineStore.getState().clearImage();
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: () => Promise.resolve({ success: true, execution_id: "x", image: "UE5HIQ==" }),
      }),
    );
  });

  afterEach(() => {
    cleanup();
    usePipelineStore.setState({ isReadOnly: false });
    document.body.innerHTML = "";
    vi.unstubAllGlobals();
  });

  it.each(uploads)("is stored as PNG when it comes from %s", async (_name, upload) => {
    upload();

    await waitFor(() => expect(usePipelineStore.getState().originalImage).not.toBeNull());
    expect(usePipelineStore.getState()).toMatchObject({
      originalImage: "UE5HIQ==",
      imageFormat: "png",
    });
  });

  it("shows in the Original pane", async () => {
    pickInPreviewPane();

    const image = await screen.findByAltText<HTMLImageElement>("Original");
    expect(image.src).toBe("data:image/png;base64,UE5HIQ==");
  });
});
