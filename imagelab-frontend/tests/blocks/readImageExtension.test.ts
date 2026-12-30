// @vitest-environment jsdom
import * as Blockly from "blockly";
import { afterEach, beforeAll, beforeEach, describe, expect, it } from "vitest";
import {
  markWorkspaceTearingDown,
  registerReadImageExtension,
  withImageClearSuppressed,
} from "../../src/blocks/extensions/readImageExtension";
import { loadPersistedImageState } from "../../src/hooks/imagePersistence";
import { usePipelineStore } from "../../src/store/pipelineStore";

const TEST_BLOCK = "test_read_image";

beforeAll(() => {
  registerReadImageExtension();
  Blockly.common.defineBlocksWithJsonArray([
    {
      type: TEST_BLOCK,
      message0: "Read image %1",
      args0: [{ type: "field_label_serializable", name: "filename_label", text: "No image" }],
      extensions: ["read_image_upload"],
    },
  ]);
});

describe("read image block disposal", () => {
  beforeEach(() => {
    localStorage.clear();
    usePipelineStore.getState().clearShareContext();
    usePipelineStore.getState().clearImage();
  });

  afterEach(() => {
    usePipelineStore.getState().clearShareContext();
  });

  it("clears the image when the block is deleted", () => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock(TEST_BLOCK);
    usePipelineStore.getState().setOriginalImage("abc", "png", "Main.png");
    block.dispose(false);
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });

  it("keeps the image when the workspace is torn down", () => {
    const ws = new Blockly.Workspace();
    ws.newBlock(TEST_BLOCK);
    usePipelineStore.getState().setOriginalImage("abc", "png", "Main.png");
    markWorkspaceTearingDown(ws);
    ws.dispose();
    expect(usePipelineStore.getState().originalImage).toBe("abc");
  });

  it("releases temporary suppression after success so later deletion still clears", () => {
    const ws = new Blockly.Workspace();
    ws.newBlock(TEST_BLOCK);
    usePipelineStore.getState().setOriginalImage("abc", "png", "Main.png");

    withImageClearSuppressed(ws, () => {
      ws.clear();
    });
    expect(usePipelineStore.getState().originalImage).toBe("abc");
    expect(loadPersistedImageState()?.filename).toBe("Main.png");

    const nextBlock = ws.newBlock(TEST_BLOCK);
    nextBlock.dispose(false);
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });

  it("releases temporary suppression when the callback throws", () => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock(TEST_BLOCK);
    usePipelineStore.getState().setOriginalImage("abc", "png", "Main.png");

    expect(() =>
      withImageClearSuppressed(ws, () => {
        ws.clear();
        throw new Error("boom");
      }),
    ).toThrow("boom");
    expect(block.disposed).toBe(true);
    expect(loadPersistedImageState()?.filename).toBe("Main.png");

    const nextBlock = ws.newBlock(TEST_BLOCK);
    nextBlock.dispose(false);
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });

  it("does not overwrite or delete the saved image in localStorage during a view share", () => {
    usePipelineStore.getState().setOriginalImage("user-img", "png", "Main.png");
    usePipelineStore.getState().setShareViewContext("Shared", 1, "view-token");

    usePipelineStore.getState().setOriginalImage("temp-img", "jpeg", "Temp.jpg");
    expect(usePipelineStore.getState().originalImage).toBe("temp-img");
    expect(loadPersistedImageState()).toEqual({
      image: "user-img",
      format: "png",
      filename: "Main.png",
    });

    usePipelineStore.getState().clearImage();
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toEqual({
      image: "user-img",
      format: "png",
      filename: "Main.png",
    });
  });

  it("does not overwrite or delete the saved image in localStorage during an edit share, including Read Image deletion", () => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock(TEST_BLOCK);
    usePipelineStore.getState().setOriginalImage("user-img", "png", "Main.png");
    usePipelineStore.getState().setShareEditContext("pipe-1", "Shared", 1, "edit-token");

    usePipelineStore.getState().setOriginalImage("temp-img", "jpeg", "Temp.jpg");
    expect(loadPersistedImageState()?.filename).toBe("Main.png");

    block.dispose(false);
    expect(usePipelineStore.getState().originalImage).toBeNull();
    expect(loadPersistedImageState()).toEqual({
      image: "user-img",
      format: "png",
      filename: "Main.png",
    });

    usePipelineStore.getState().clearShareContext();
    usePipelineStore.getState().setOriginalImage("new-img", "png", "New.png");
    expect(loadPersistedImageState()?.filename).toBe("New.png");
    usePipelineStore.getState().clearImage();
    expect(loadPersistedImageState()).toBeNull();
    ws.dispose();
  });
});
