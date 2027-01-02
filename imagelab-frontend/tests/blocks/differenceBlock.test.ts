// @vitest-environment jsdom
import * as Blockly from "blockly";
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { markWorkspaceTearingDown } from "../../src/blocks/extensions/readImageExtension";
import { operatorDocs } from "../../src/data/operatorDocs";
import * as pipelineApi from "../../src/api/pipeline";
import { extractPipeline } from "../../src/hooks/usePipeline";
import * as usePipelineMod from "../../src/hooks/usePipeline";
import { usePipelineRun } from "../../src/hooks/usePipelineRun";
import { usePipelineStore } from "../../src/store/pipelineStore";
import * as validateMod from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "arithmetic_difference";

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

beforeEach(() => {
  usePipelineStore.getState().clearSecondImage();
});

function label(block: Blockly.Block) {
  return block.getFieldValue("second_filename_label");
}

describe("arithmetic_difference block", () => {
  it("is in the Two Images category and operatorDocs", () => {
    const category = categories.find((c) => c.name === "Two Images");
    expect(category?.blocks.map((b) => b.type)).toContain(BLOCK_TYPE);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
  });

  it("extracts a step without its label or upload button as params", () => {
    const ws = new Blockly.Workspace();
    const reader = ws.newBlock("basic_readimage");
    const block = ws.newBlock(BLOCK_TYPE);
    reader.nextConnection?.connect(block.previousConnection!);
    usePipelineStore.getState().setSecondImage("abc", "after.png");

    const step = extractPipeline(ws as unknown as Blockly.WorkspaceSvg).find(
      (s) => s.type === BLOCK_TYPE,
    );
    expect(step?.params).toEqual({});
    ws.dispose();
  });

  it("shows the second image's file name, also on blocks added later", () => {
    const ws = new Blockly.Workspace();
    const first = ws.newBlock(BLOCK_TYPE);
    expect(label(first)).toBe("No image");

    usePipelineStore.getState().setSecondImage("abc", "after.png");
    expect(label(first)).toBe("after.png");
    expect(label(ws.newBlock(BLOCK_TYPE))).toBe("after.png");

    usePipelineStore.getState().clearSecondImage();
    expect(label(first)).toBe("No image");
    ws.dispose();
  });

  it("does not save the file name with the workspace", () => {
    const ws = new Blockly.Workspace();
    ws.newBlock(BLOCK_TYPE);
    usePipelineStore.getState().setSecondImage("abc", "after.png");
    const saved = JSON.stringify(Blockly.serialization.workspaces.save(ws));
    expect(saved).not.toContain("after.png");
    ws.dispose();
  });

  it("reads the chosen file into the store", async () => {
    const ws = new Blockly.Workspace();
    ws.newBlock(BLOCK_TYPE);
    const inputs = document.body.querySelectorAll<HTMLInputElement>("input[type=file]");
    const input = inputs[inputs.length - 1];
    const file = new File([new Uint8Array([1, 2, 3])], "after.png", { type: "image/png" });
    Object.defineProperty(input, "files", { value: [file], configurable: true });

    input.dispatchEvent(new Event("change"));

    await vi.waitFor(() =>
      expect(usePipelineStore.getState().secondImageFilename).toBe("after.png"),
    );
    expect(usePipelineStore.getState().secondImage).toBe("AQID");
    ws.dispose();
  });

  it("forgets the second image when the last block using it is deleted", () => {
    const ws = new Blockly.Workspace();
    const first = ws.newBlock(BLOCK_TYPE);
    const second = ws.newBlock(BLOCK_TYPE);
    usePipelineStore.getState().setSecondImage("abc", "after.png");

    first.dispose(false);
    expect(usePipelineStore.getState().secondImage).toBe("abc");

    second.dispose(false);
    expect(usePipelineStore.getState().secondImage).toBeNull();
    ws.dispose();
  });

  it("keeps the second image when the workspace is torn down", () => {
    const ws = new Blockly.Workspace();
    ws.newBlock(BLOCK_TYPE);
    usePipelineStore.getState().setSecondImage("abc", "after.png");
    markWorkspaceTearingDown(ws);
    ws.dispose();
    expect(usePipelineStore.getState().secondImage).toBe("abc");
  });
});

describe("running a pipeline with a second image", () => {
  beforeEach(() => {
    usePipelineStore.setState({ originalImage: "main", imageFormat: "png", isExecuting: false });
    vi.spyOn(usePipelineMod, "extractExecutableGraph").mockReturnValue({
      nodes: [{ id: "n1", type: BLOCK_TYPE, params: {} }],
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

  async function runAndGetRequest() {
    const execute = vi
      .spyOn(pipelineApi, "executePipeline")
      .mockResolvedValue({ success: true, image: "out", step_results: [] });
    const { result } = renderHook(() => usePipelineRun({} as Parameters<typeof usePipelineRun>[0]));
    await act(async () => {
      await result.current.run();
    });
    return execute.mock.calls[0][0];
  }

  it("sends the second image with the request", async () => {
    usePipelineStore.getState().setSecondImage("second", "after.png");
    const request = await runAndGetRequest();
    expect(request.image).toBe("main");
    expect(request.second_image).toBe("second");
  });

  it("leaves second_image out when there is none", async () => {
    const request = await runAndGetRequest();
    expect(request).not.toHaveProperty("second_image");
  });
});
