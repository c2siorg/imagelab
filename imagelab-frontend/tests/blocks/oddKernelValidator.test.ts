// @vitest-environment jsdom
import * as Blockly from "blockly";
import { beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

describe("odd_kernel_validator", () => {
  it.each([
    ["blurring_applygaussianblur", "widthSize"],
    ["blurring_applygaussianblur", "heightSize"],
    ["blurring_applymedianblur", "kernelSize"],
  ])("%s rounds an even %s up to the next odd number", (type, field) => {
    const ws = new Blockly.Workspace();
    const block = ws.newBlock(type);
    block.setFieldValue(4, field);
    expect(block.getFieldValue(field)).toBe(5);
    block.setFieldValue(7, field);
    expect(block.getFieldValue(field)).toBe(7);
    ws.dispose();
  });
});
