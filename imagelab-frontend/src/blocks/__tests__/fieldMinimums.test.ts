/**
 * @vitest-environment jsdom
 */
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { registerAllBlocks } from "../definitions";

describe("number field minimums match what the backend accepts", () => {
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
    ["blurring_applyblur", "widthSize", 0, 1],
    ["blurring_applyblur", "widthSize", 3, 3],
    ["blurring_applyblur", "heightSize", 0, 1],
    ["blurring_applyblur", "heightSize", 3, 3],
    ["geometric_rotateimage", "scale", 0, 0.01],
    ["geometric_rotateimage", "scale", 0.5, 0.5],
  ] as const)("%s %s: %s is stored as %s", (blockType, field, input, expected) => {
    expect(setField(blockType, field, input)).toBe(expected);
  });
});
