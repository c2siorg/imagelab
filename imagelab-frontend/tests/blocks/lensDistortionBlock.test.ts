// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "augmentation_lensdistortion";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  k1: 0.3,
  k2: 0.0,
  zoom: 1.0,
  border_mode: "CONSTANT",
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

describe("augmentation_lensdistortion block", () => {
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

      block.setFieldValue(-5, "k1");
      expect(block.getFieldValue("k1")).toBe(-1.0);

      block.setFieldValue(5, "k1");
      expect(block.getFieldValue("k1")).toBe(1.0);

      block.setFieldValue(0.1, "zoom");
      expect(block.getFieldValue("zoom")).toBe(0.5);

      block.setFieldValue(5.0, "zoom");
      expect(block.getFieldValue("zoom")).toBe(2.0);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(-0.25, "k1");
      block.setFieldValue(0.1, "k2");
      block.setFieldValue(1.2, "zoom");
      block.setFieldValue("REFLECT_101", "border_mode");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        k1: -0.25,
        k2: 0.1,
        zoom: 1.2,
        border_mode: "REFLECT_101",
      });
    });
  });

  it("is registered in the Augmentation sidebar category and operatorDocs", () => {
    const augCat = categories.find((c) => c.name === "Augmentation");
    expect(augCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(4);
  });
});
