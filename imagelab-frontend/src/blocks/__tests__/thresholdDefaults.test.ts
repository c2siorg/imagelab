/**
 * @vitest-environment jsdom
 */
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { registerAllBlocks } from "../definitions";

describe("Threshold block defaults", () => {
  let workspace: Blockly.Workspace;

  beforeAll(() => {
    registerAllBlocks();
  });

  afterEach(() => {
    workspace?.dispose();
  });

  // A threshold of 0 turns every pixel that is not pure black white, so a newly
  // added block would return an almost blank image.
  it.each([
    "imageconversions_graytobinary",
    "imageconversions_colortobinary",
    "thresholding_applythreshold",
  ])("%s starts at mid-gray, not 0", (type) => {
    workspace = new Blockly.Workspace();
    const block = workspace.newBlock(type);
    expect(block.getFieldValue("thresholdValue")).toBe(127);
    expect(block.getFieldValue("maxValue")).toBe(255);
  });
});
