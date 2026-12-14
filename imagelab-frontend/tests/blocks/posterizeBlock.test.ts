// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "augmentation_posterize";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  mode: "POSTERIZE",
  bits: 4,
  threshold: 128,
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

describe("augmentation_posterize block", () => {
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

      block.setFieldValue(0, "bits");
      expect(block.getFieldValue("bits")).toBe(1);

      block.setFieldValue(10, "bits");
      expect(block.getFieldValue("bits")).toBe(7);

      block.setFieldValue(-10, "threshold");
      expect(block.getFieldValue("threshold")).toBe(0);

      block.setFieldValue(300, "threshold");
      expect(block.getFieldValue("threshold")).toBe(255);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("BOTH", "mode");
      block.setFieldValue(3, "bits");
      block.setFieldValue(100, "threshold");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        mode: "BOTH",
        bits: 3,
        threshold: 100,
      });
    });
  });

  it("is registered in the Augmentation sidebar category and operatorDocs", () => {
    const augCat = categories.find((c) => c.name === "Augmentation");
    expect(augCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(3);
  });
});
