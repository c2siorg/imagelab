// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "blurring_stackblur";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  width: 5,
  height: 5,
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

describe("blurring_stackblur block", () => {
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

      block.setFieldValue(1, "width");
      expect(block.getFieldValue("width")).toBe(3);

      block.setFieldValue(99, "width");
      expect(block.getFieldValue("width")).toBe(51);

      block.setFieldValue(0, "height");
      expect(block.getFieldValue("height")).toBe(3);

      block.setFieldValue(100, "height");
      expect(block.getFieldValue("height")).toBe(51);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(9, "width");
      block.setFieldValue(11, "height");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        width: 9,
        height: 11,
      });
    });
  });

  it("is registered in the Blurring sidebar category and operatorDocs", () => {
    const blurCat = categories.find((c) => c.name === "Blurring");
    expect(blurCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(2);
  });
});
