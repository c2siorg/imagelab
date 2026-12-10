// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "drawingoperations_gridoverlay";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  rows: 3,
  cols: 3,
  show_crosshair: "FALSE",
  color: "#00ff00",
  thickness: 1,
  opacity: 0.7,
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

describe("drawingoperations_gridoverlay block", () => {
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

      block.setFieldValue(0, "rows");
      expect(block.getFieldValue("rows")).toBe(1);

      block.setFieldValue(100, "rows");
      expect(block.getFieldValue("rows")).toBe(50);

      block.setFieldValue(0, "opacity");
      expect(block.getFieldValue("opacity")).toBe(0.1);

      block.setFieldValue(2, "opacity");
      expect(block.getFieldValue("opacity")).toBe(1.0);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(4, "rows");
      block.setFieldValue(4, "cols");
      block.setFieldValue(true, "show_crosshair");
      block.setFieldValue("#ff0000", "color");
      block.setFieldValue(2, "thickness");
      block.setFieldValue(0.5, "opacity");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        rows: 4,
        cols: 4,
        show_crosshair: "TRUE",
        color: "#ff0000",
        thickness: 2,
        opacity: 0.5,
      });
    });
  });

  it("is registered in the Drawing sidebar category and operatorDocs", () => {
    const drawCat = categories.find((c) => c.name === "Drawing");
    expect(drawCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(6);
  });

  it("reports 3 output channels when applied to a grayscale input in graph validation", () => {
    const invalidResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "grid", type: BLOCK_TYPE, params: { rows: 3, cols: 3 } },
          { id: "adapt", type: "thresholding_adaptivethreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "grid" },
          { from: "grid", to: "adapt" },
        ],
      },
      1,
    );
    expect(invalidResult.valid).toBe(false);
    expect(invalidResult.warnings.length).toBeGreaterThan(0);

    const validResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "grid", type: BLOCK_TYPE, params: { rows: 3, cols: 3 } },
        ],
        edges: [{ from: "read", to: "grid" }],
      },
      1,
    );
    expect(validResult.valid).toBe(true);
    expect(validResult.warnings).toEqual([]);
  });
});
