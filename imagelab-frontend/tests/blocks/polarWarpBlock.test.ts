// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";

const BLOCK_TYPE = "geometric_polarwarp";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  mode: "LINEAR_POLAR",
  direction: "FORWARD",
  center_x_pct: 50,
  center_y_pct: 50,
  max_radius_pct: 50,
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

describe("geometric_polarwarp block", () => {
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

      block.setFieldValue(-10, "center_x_pct");
      expect(block.getFieldValue("center_x_pct")).toBe(0);

      block.setFieldValue(150, "center_y_pct");
      expect(block.getFieldValue("center_y_pct")).toBe(100);

      block.setFieldValue(1, "max_radius_pct");
      expect(block.getFieldValue("max_radius_pct")).toBe(5);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("LOG_POLAR", "mode");
      block.setFieldValue("INVERSE", "direction");
      block.setFieldValue(40, "center_x_pct");
      block.setFieldValue(60, "center_y_pct");
      block.setFieldValue(75, "max_radius_pct");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        mode: "LOG_POLAR",
        direction: "INVERSE",
        center_x_pct: 40,
        center_y_pct: 60,
        max_radius_pct: 75,
      });
    });
  });

  it("is registered in the Geometric sidebar category and operatorDocs", () => {
    const geoCat = categories.find((c) => c.name === "Geometric");
    expect(geoCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(5);
  });
});
