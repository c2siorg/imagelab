/**
 * @vitest-environment jsdom
 */
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { registerAllBlocks } from "../definitions";

describe("Blur, Gaussian Blur and Box Filter kernel size limits", () => {
  let workspace: Blockly.Workspace;

  beforeAll(() => {
    registerAllBlocks();
  });

  afterEach(() => {
    workspace?.dispose();
  });

  function setField(blockType: string, field: string, value: number): number {
    workspace = new Blockly.Workspace();
    const block = workspace.newBlock(blockType);
    block.setFieldValue(value, field);
    return block.getFieldValue(field) as number;
  }

  it.each([
    ["blurring_applyblur", "widthSize"],
    ["blurring_applyblur", "heightSize"],
    ["blurring_applygaussianblur", "widthSize"],
    ["blurring_applygaussianblur", "heightSize"],
    ["filtering_boxfilter", "width"],
    ["filtering_boxfilter", "height"],
  ])("keeps %s %s between 1 and 99", (blockType, field) => {
    expect(setField(blockType, field, 0)).toBe(1);
    expect(setField(blockType, field, 99)).toBe(99);
    expect(setField(blockType, field, 100)).toBe(99);
    expect(setField(blockType, field, 12001)).toBe(99);
  });
});
