// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "filtering_dog";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  sigma_low: 1.0,
  sigma_high: 2.5,
  ksize: 0,
  normalize: "TRUE",
  output_mode: "GRAYSCALE",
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

describe("filtering_dog block", () => {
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

      block.setFieldValue(0, "sigma_low");
      expect(block.getFieldValue("sigma_low")).toBe(0.3);

      block.setFieldValue(50, "sigma_high");
      expect(block.getFieldValue("sigma_high")).toBe(25);

      block.setFieldValue(50, "ksize");
      expect(block.getFieldValue("ksize")).toBe(31);
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue(1.5, "sigma_low");
      block.setFieldValue(3.5, "sigma_high");
      block.setFieldValue(5, "ksize");
      block.setFieldValue(false, "normalize");
      block.setFieldValue("PRESERVE_CHANNELS", "output_mode");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        sigma_low: 1.5,
        sigma_high: 3.5,
        ksize: 5,
        normalize: "FALSE",
        output_mode: "PRESERVE_CHANNELS",
      });
    });
  });

  it("is registered in the Filtering sidebar category and operatorDocs", () => {
    const filtCat = categories.find((c) => c.name === "Filtering");
    expect(filtCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(5);
  });

  it("reports mode-dependent output channels in graph validation", () => {
    const grayResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "dog", type: BLOCK_TYPE, params: { output_mode: "GRAYSCALE" } },
          { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "dog" },
          { from: "dog", to: "otsu" },
        ],
      },
      3,
    );
    expect(grayResult.valid).toBe(true);
    expect(grayResult.warnings).toEqual([]);

    const preserveResult = validatePipelineGraph(
      {
        nodes: [
          { id: "read", type: "basic_readimage", params: {} },
          { id: "dog", type: BLOCK_TYPE, params: { output_mode: "PRESERVE_CHANNELS" } },
          { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
        ],
        edges: [
          { from: "read", to: "dog" },
          { from: "dog", to: "otsu" },
        ],
      },
      3,
    );
    expect(preserveResult.valid).toBe(false);
    expect(preserveResult.warnings.length).toBeGreaterThan(0);
  });
});
