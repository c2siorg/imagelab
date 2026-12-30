// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { categories } from "../../src/blocks/categories";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { operatorDocs } from "../../src/data/operatorDocs";

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

function withBlock<T>(type: string, fn: (block: Blockly.Block) => T): T {
  const ws = new Blockly.Workspace();
  try {
    return fn(ws.newBlock(type));
  } finally {
    ws.dispose();
  }
}

describe("frequency_dftspectrum block", () => {
  it("uses log scale by default", () => {
    withBlock("frequency_dftspectrum", (block) => {
      expect(block.getFieldValue("log_scale")).toBe("TRUE");
    });
  });
});

describe("frequency_filter block", () => {
  it("defaults to a Gaussian low-pass with a cutoff of 30 and order of 2", () => {
    withBlock("frequency_filter", (block) => {
      expect(block.getFieldValue("filter_type")).toBe("LOW_PASS");
      expect(block.getFieldValue("shape")).toBe("GAUSSIAN");
      expect(block.getFieldValue("cutoff")).toBe(30);
      expect(block.getFieldValue("order")).toBe(2);
    });
  });

  it("clamps the cutoff to [1, 500] and order to [1, 10] as whole numbers", () => {
    withBlock("frequency_filter", (block) => {
      block.setFieldValue(0, "cutoff");
      expect(block.getFieldValue("cutoff")).toBe(1);
      block.setFieldValue(9999, "cutoff");
      expect(block.getFieldValue("cutoff")).toBe(500);
      block.setFieldValue(12.6, "cutoff");
      expect(block.getFieldValue("cutoff")).toBe(13);
      block.setFieldValue(0, "order");
      expect(block.getFieldValue("order")).toBe(1);
      block.setFieldValue(99, "order");
      expect(block.getFieldValue("order")).toBe(10);
      block.setFieldValue(3.6, "order");
      expect(block.getFieldValue("order")).toBe(4);
    });
  });

  it("offers both filter types and all three shapes", () => {
    withBlock("frequency_filter", (block) => {
      const values = (name: string) =>
        (block.getField(name) as Blockly.FieldDropdown).getOptions().map((option) => option[1]);
      expect(values("filter_type")).toEqual(["LOW_PASS", "HIGH_PASS"]);
      expect(values("shape")).toEqual(["GAUSSIAN", "IDEAL", "BUTTERWORTH"]);
    });
  });
});

describe("Frequency Domain category", () => {
  it("lists both blocks and documents them in operatorDocs", () => {
    const frequency = categories.find((category) => category.name === "Frequency Domain");
    expect(frequency?.blocks.map((block) => block.type)).toEqual([
      "frequency_dftspectrum",
      "frequency_filter",
    ]);
    for (const type of ["frequency_dftspectrum", "frequency_filter"]) {
      expect(operatorDocs[type]?.parameters.length).toBeGreaterThan(0);
    }
  });
});
