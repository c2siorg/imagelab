// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "imageconversions_chromakey";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  key_color: "#00ff00",
  hue_tolerance: 18,
  min_saturation: 40,
  min_value: 40,
  feather: 0,
  output_mode: "BGRA_TRANSPARENT",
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

describe("imageconversions_chromakey block", () => {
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

      block.setFieldValue(0, "hue_tolerance");
      expect(block.getFieldValue("hue_tolerance")).toBe(1);

      block.setFieldValue(100, "hue_tolerance");
      expect(block.getFieldValue("hue_tolerance")).toBe(60);

      block.setFieldValue(-5, "feather");
      expect(block.getFieldValue("feather")).toBe(0);

      block.setFieldValue(50, "feather");
      expect(block.getFieldValue("feather")).toBe(21);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("#0000ff", "key_color");
      block.setFieldValue(22, "hue_tolerance");
      block.setFieldValue(50, "min_saturation");
      block.setFieldValue(30, "min_value");
      block.setFieldValue(5, "feather");
      block.setFieldValue("MASK", "output_mode");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        key_color: "#0000ff",
        hue_tolerance: 22,
        min_saturation: 50,
        min_value: 30,
        feather: 5,
        output_mode: "MASK",
      });
    });
  });

  it("is registered in the Conversions sidebar category and operatorDocs", () => {
    const convCat = categories.find((c) => c.name === "Conversions");
    expect(convCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(6);
  });

  it("reports mode-dependent output channels in graph validation", () => {
    const maskResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "ck", type: BLOCK_TYPE, params: { output_mode: "MASK" } },
          { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "ck" },
          { from: "ck", to: "otsu" },
        ],
      },
      3,
    );
    expect(maskResult.valid).toBe(true);
    expect(maskResult.warnings).toEqual([]);

    const bgraResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "ck", type: BLOCK_TYPE, params: { output_mode: "BGRA_TRANSPARENT" } },
          { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "ck" },
          { from: "ck", to: "otsu" },
        ],
      },
      3,
    );
    expect(bgraResult.valid).toBe(false);
    expect(bgraResult.warnings.length).toBeGreaterThan(0);
  });
});
