// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";
import { extractPipeline } from "../../src/hooks/usePipeline";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

const BLOCK_TYPE = "sobelderivatives_kirsch";

const EXPECTED_DEFAULTS: Record<string, string | number | boolean> = {
  direction: "ALL_MAX",
  normalize: "TRUE",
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

describe("sobelderivatives_kirsch block", () => {
  it("is defined with the backend params and their defaults", () => {
    withWorkspace((ws) => {
      const block = ws.newBlock(BLOCK_TYPE);
      for (const [name, value] of Object.entries(EXPECTED_DEFAULTS)) {
        expect(block.getFieldValue(name), name).toBe(value);
      }
    });
  });

  it("extracts its params into a pipeline step after a read image block", () => {
    withWorkspace((ws) => {
      const reader = ws.newBlock("basic_readimage");
      const block = ws.newBlock(BLOCK_TYPE);

      block.setFieldValue("NE", "direction");
      block.setFieldValue(false, "normalize");

      reader.nextConnection?.connect(block.previousConnection!);

      const pipeline = extractPipeline(ws as unknown as Blockly.WorkspaceSvg);
      const step = pipeline.find((s) => s.type === BLOCK_TYPE);
      expect(step).toBeDefined();
      expect(step?.params).toEqual({
        direction: "NE",
        normalize: "FALSE",
      });
    });
  });

  it("is registered in the Sobel Derivatives sidebar category and operatorDocs", () => {
    const sobelCat = categories.find((c) => c.name === "Sobel Derivatives");
    expect(sobelCat?.blocks.some((b) => b.type === BLOCK_TYPE)).toBe(true);
    expect(operatorDocs[BLOCK_TYPE]).toBeDefined();
    expect(operatorDocs[BLOCK_TYPE].parameters.length).toBeGreaterThanOrEqual(2);
  });

  it("reports 1 output channel for BGR input and 4 for BGRA in graph validation", () => {
    const graph = {
      nodes: [
        { id: "read", type: "basic_readimage", params: {} },
        { id: "kirsch", type: BLOCK_TYPE, params: { direction: "ALL_MAX", normalize: "TRUE" } },
        { id: "otsu", type: "thresholding_otsuthreshold", params: {} },
      ],
      edges: [
        { from: "read", to: "kirsch" },
        { from: "kirsch", to: "otsu" },
      ],
    };
    const bgrResult = validatePipelineGraph(graph, 3);
    expect(bgrResult.valid).toBe(true);
    expect(bgrResult.warnings).toEqual([]);

    const bgraResult = validatePipelineGraph(graph, 4);
    expect(bgraResult.valid).toBe(false);
    expect(bgraResult.warnings.length).toBeGreaterThan(0);
  });
});
