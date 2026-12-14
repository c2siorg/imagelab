// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "filtering_highpass";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  mode: "HIGH_PASS",
  kernel_size: 9,
  strength: 1.0,
  bias: 128,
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

describe("filtering_highpass block", () => {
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

      block.setFieldValue(1, "kernel_size");
      expect(block.getFieldValue("kernel_size")).toBe(3);

      block.setFieldValue(99, "kernel_size");
      expect(block.getFieldValue("kernel_size")).toBe(31);

      block.setFieldValue(0, "strength");
      expect(block.getFieldValue("strength")).toBe(0.1);

      block.setFieldValue(10, "strength");
      expect(block.getFieldValue("strength")).toBe(4.0);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("DETAIL_BOOST", "mode");
      block.setFieldValue(15, "kernel_size");
      block.setFieldValue(2.0, "strength");
      block.setFieldValue(120, "bias");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        mode: "DETAIL_BOOST",
        kernel_size: 15,
        strength: 2.0,
        bias: 120,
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
