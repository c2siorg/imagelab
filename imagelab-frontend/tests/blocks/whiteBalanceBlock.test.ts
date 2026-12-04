// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "imageconversions_whitebalance";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  mode: "GRAY_WORLD",
  temperature: 0,
  tint: 0,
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

describe("imageconversions_whitebalance block", () => {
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

      block.setFieldValue(-200, "temperature");
      expect(block.getFieldValue("temperature")).toBe(-100);

      block.setFieldValue(200, "temperature");
      expect(block.getFieldValue("temperature")).toBe(100);

      block.setFieldValue(-150, "tint");
      expect(block.getFieldValue("tint")).toBe(-100);

      block.setFieldValue(150, "tint");
      expect(block.getFieldValue("tint")).toBe(100);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("MANUAL", "mode");
      block.setFieldValue(40, "temperature");
      block.setFieldValue(-15, "tint");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        mode: "MANUAL",
        temperature: 40,
        tint: -15,
      });
    });
  });

  it("is registered in the Conversions sidebar category and operatorDocs", () => {
    const convCat = categories.find((c) => c.name === "Conversions");
    expect(convCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(3);
  });
});
