/**
 * @vitest-environment jsdom
 */
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { registerAllBlocks } from "../definitions";

describe("Bilateral, Erosion and Dilation limits", () => {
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
    [31, 31],
    [32, 31],
    [501, 31],
  ])("caps Bilateral filterSize %d at %d", (input, expected) => {
    expect(setField("filtering_bilateral", "filterSize", input)).toBe(expected);
  });

  it.each(["filtering_erosion", "filtering_dilation"])("caps %s iteration at 100", (blockType) => {
    expect(setField(blockType, "iteration", 100)).toBe(100);
    expect(setField(blockType, "iteration", 20000)).toBe(100);
  });

  it.each([
    ["filtering_bilateral", "filterSize"],
    ["filtering_erosion", "iteration"],
    ["filtering_dilation", "iteration"],
  ])("raises %s %s below 1 to 1", (blockType, field) => {
    expect(setField(blockType, field, 0)).toBe(1);
  });
});
