// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "segmentation_grabcut";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  margin_percent: 10,
  iterations: 3,
  output_mode: "FOREGROUND",
  overlay_color: "#00ff00",
};

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

function withWorkspace<T>(fn: (ws: Blockly.Workspace) => T): T {
  const ws = new Blockly.Workspace();
  try {
    return fn(ws);
  } finally {
    ws.dispose();
  }
}

describe("segmentation_grabcut block", () => {
  it("is defined with the backend params and their defaults", () => {
    withWorkspace((ws) => {
      const block = ws.newBlock(BLOCK_TYPE);
      for (const [name, value] of Object.entries(EXPECTED_DEFAULTS)) {
        expect(block.getFieldValue(name), name).toBe(value);
      }
    });
  });

  it("clamps numeric fields to the accepted ranges", () => {
    withWorkspace((ws) => {
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(0, "margin_percent");
      expect(block.getFieldValue("margin_percent")).toBe(5);

      block.setFieldValue(80, "margin_percent");
      expect(block.getFieldValue("margin_percent")).toBe(45);

      block.setFieldValue(0, "iterations");
      expect(block.getFieldValue("iterations")).toBe(1);

      block.setFieldValue(25, "iterations");
      expect(block.getFieldValue("iterations")).toBe(10);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(15, "margin_percent");
      block.setFieldValue(5, "iterations");
      block.setFieldValue("MASK", "output_mode");
      block.setFieldValue("#ff00ff", "overlay_color");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        margin_percent: 15,
        iterations: 5,
        output_mode: "MASK",
        overlay_color: "#ff00ff",
      });
    });
  });

  it("is registered in the Segmentation sidebar category and operatorDocs", () => {
    const segCat = categories.find((c) => c.name === "Segmentation");
    expect(segCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(4);
  });
});
