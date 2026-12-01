// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "filtering_emboss";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  direction: "SE",
  strength: 1.0,
  bias: 128,
  grayscale: "FALSE",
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

describe("filtering_emboss block", () => {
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

      block.setFieldValue(0, "strength");
      expect(block.getFieldValue("strength")).toBe(0.1);

      block.setFieldValue(10, "strength");
      expect(block.getFieldValue("strength")).toBe(5.0);

      block.setFieldValue(-10, "bias");
      expect(block.getFieldValue("bias")).toBe(0);

      block.setFieldValue(300, "bias");
      expect(block.getFieldValue("bias")).toBe(255);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("NW", "direction");
      block.setFieldValue(2.0, "strength");
      block.setFieldValue(100, "bias");
      block.setFieldValue(true, "grayscale");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        direction: "NW",
        strength: 2.0,
        bias: 100,
        grayscale: "TRUE",
      });
    });
  });

  it("is registered in the Filtering sidebar category and operatorDocs", () => {
    const filteringCat = categories.find((c) => c.name === "Filtering");
    expect(filteringCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(4);
  });
});
