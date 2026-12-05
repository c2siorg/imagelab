// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";

const BLOCK_TYPE = "segmentation_kmeans";

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

function withBlock<T>(fn: (block: Blockly.Block) => T): T {
  const ws = new Blockly.Workspace();
  try {
    return fn(ws.newBlock(BLOCK_TYPE));
  } finally {
    ws.dispose();
  }
}

describe("segmentation_kmeans seed field", () => {
  it("defaults the seed to 0", () => {
    withBlock((block) => {
      expect(block.getFieldValue("seed")).toBe(0);
    });
  });

  it("clamps the seed to the [0, 99999] range", () => {
    withBlock((block) => {
      block.setFieldValue(-4, "seed");
      expect(block.getFieldValue("seed")).toBe(0);
      block.setFieldValue(123456, "seed");
      expect(block.getFieldValue("seed")).toBe(99999);
    });
  });

  it("only allows whole numbers", () => {
    withBlock((block) => {
      block.setFieldValue(12.7, "seed");
      expect(block.getFieldValue("seed")).toBe(13);
    });
  });
});
