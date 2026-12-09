// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "geometric_shear";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  shear_x: 0.2,
  shear_y: 0.0,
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

describe("geometric_shear block", () => {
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

      block.setFieldValue(-5, "shear_x");
      expect(block.getFieldValue("shear_x")).toBe(-1.0);

      block.setFieldValue(5, "shear_x");
      expect(block.getFieldValue("shear_x")).toBe(1.0);

      block.setFieldValue(-3, "shear_y");
      expect(block.getFieldValue("shear_y")).toBe(-1.0);

      block.setFieldValue(3, "shear_y");
      expect(block.getFieldValue("shear_y")).toBe(1.0);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(-0.3, "shear_x");
      block.setFieldValue(0.15, "shear_y");
      block.setFieldValue("REFLECT_101", "border_mode");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        shear_x: -0.3,
        shear_y: 0.15,
        border_mode: "REFLECT_101",
      });
    });
  });

  it("is registered in the Geometric sidebar category and operatorDocs", () => {
    const geoCat = categories.find((c) => c.name === "Geometric");
    expect(geoCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(3);
  });
});
