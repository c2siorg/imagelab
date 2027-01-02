// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { usePipelineStore } from "../../src/store/pipelineStore";

const BLOCK_TYPE = "detection_templatematch";

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

beforeEach(() => {
  usePipelineStore.getState().clearSecondImage();
});

describe("detection_templatematch block", () => {
  it("is in the Two Images category and operatorDocs", () => {
    const category = categories.find((c) => c.name === "Two Images");
    expect(category?.blocks.map((b) => b.type)).toContain(BLOCK_TYPE);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
  });

  it("sends its settings, but not its label or upload icon", () => {
    const ws = new Blockly.Workspace();
    const reader = ws.newBlock("basic_readimage");
    const block = ws.newBlock(BLOCK_TYPE);
    reader.nextConnection?.connect(block.previousConnection!);
    block.setFieldValue(0.6, "threshold");

    const step = extractPipeline(ws as unknown as Blockly.WorkspaceSvg).find(
      (s) => s.type === BLOCK_TYPE,
    );
    expect(step?.params).toEqual({ threshold: 0.6, rgbcolors_input: "#00ff00", thickness: 2 });
    ws.dispose();
  });

  it("keeps threshold between 0 and 1", () => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock(BLOCK_TYPE);
    block.setFieldValue(5, "threshold");
    expect(block.getFieldValue("threshold")).toBe(1);
    block.setFieldValue(-1, "threshold");
    expect(block.getFieldValue("threshold")).toBe(0);
    ws.dispose();
  });

  it("shares the second image with Difference with Second Image", () => {
    const ws = new Blockly.Workspace();
    const difference = ws.newBlock("arithmetic_difference");
    const template = ws.newBlock(BLOCK_TYPE);
    usePipelineStore.getState().setSecondImage("abc", "logo.png");
    expect(template.getFieldValue("second_filename_label")).toBe("logo.png");

    difference.dispose(false);
    expect(usePipelineStore.getState().secondImage).toBe("abc");

    template.dispose(false);
    expect(usePipelineStore.getState().secondImage).toBeNull();
    ws.dispose();
  });
});
