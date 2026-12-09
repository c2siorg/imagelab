// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "thresholding_percentile";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  percentile: 50,
  threshold_type: "BINARY",
  max_value: 255,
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

describe("thresholding_percentile block", () => {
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

      block.setFieldValue(0, "percentile");
      expect(block.getFieldValue("percentile")).toBe(1);

      block.setFieldValue(120, "percentile");
      expect(block.getFieldValue("percentile")).toBe(99);

      block.setFieldValue(0, "max_value");
      expect(block.getFieldValue("max_value")).toBe(1);

      block.setFieldValue(300, "max_value");
      expect(block.getFieldValue("max_value")).toBe(255);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(75, "percentile");
      block.setFieldValue("BINARY_INV", "threshold_type");
      block.setFieldValue(200, "max_value");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        percentile: 75,
        threshold_type: "BINARY_INV",
        max_value: 200,
      });
    });
  });

  it("is registered in the Thresholding sidebar category and operatorDocs", () => {
    const threshCat = categories.find((c) => c.name === "Thresholding");
    expect(threshCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(3);
  });
});
