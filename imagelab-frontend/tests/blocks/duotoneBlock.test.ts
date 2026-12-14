// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "augmentation_duotone";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  shadow_color: "#1a1a40",
  highlight_color: "#ff9933",
  strength: 1.0,
  contrast: 1.0,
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

describe("augmentation_duotone block", () => {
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

      block.setFieldValue(-1, "strength");
      expect(block.getFieldValue("strength")).toBe(0);

      block.setFieldValue(2, "strength");
      expect(block.getFieldValue("strength")).toBe(1);

      block.setFieldValue(0.1, "contrast");
      expect(block.getFieldValue("contrast")).toBe(0.5);

      block.setFieldValue(5, "contrast");
      expect(block.getFieldValue("contrast")).toBe(2);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("#002244", "shadow_color");
      block.setFieldValue("#ffdd66", "highlight_color");
      block.setFieldValue(0.8, "strength");
      block.setFieldValue(1.4, "contrast");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        shadow_color: "#002244",
        highlight_color: "#ffdd66",
        strength: 0.8,
        contrast: 1.4,
      });
    });
  });

  it("is registered in the Augmentation sidebar category and operatorDocs", () => {
    const augCat = categories.find((c) => c.name === "Augmentation");
    expect(augCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(4);
  });

  it("reports 3 output channels when applied to grayscale input in graph validation", () => {
    const invalidResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "dt", type: BLOCK_TYPE, params: {} },
          { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "dt" },
          { from: "dt", to: "otsu" },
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
          { id: "dt", type: BLOCK_TYPE, params: {} },
        ],
        edges: [{ from: "read", to: "dt" }],
      },
      1,
    );
    expect(validResult.valid).toBe(true);
    expect(validResult.warnings).toEqual([]);
  });
});
