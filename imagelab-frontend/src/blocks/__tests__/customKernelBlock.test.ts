/**
 * @vitest-environment jsdom
 */
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { categories } from "../categories";
import { registerAllBlocks } from "../definitions";
import { operatorDocs } from "../../data/operatorDocs";

describe("Custom 2D Kernel block", () => {
  let workspace: Blockly.Workspace;

  beforeAll(() => {
    registerAllBlocks();
  });

  afterEach(() => {
    workspace?.dispose();
  });

  it("registers filtering_customkernel with expected default fields", () => {
    workspace = new Blockly.Workspace();
    const block = workspace.newBlock("filtering_customkernel");

    expect(block.getFieldValue("preset")).toBe("CUSTOM");
    expect(block.getFieldValue("size")).toBe("3");
    expect(block.getFieldValue("kernel")).toBe("0, -1, 0; -1, 5, -1; 0, -1, 0");
    expect(block.getFieldValue("normalize")).toBe("FALSE");
  });

  it("is listed in the Filtering category and documented in operatorDocs", () => {
    const filtering = categories.find((cat) => cat.name === "Filtering");
    expect(filtering?.blocks.some((b) => b.type === "filtering_customkernel")).toBe(true);
    expect(operatorDocs["filtering_customkernel"]).toBeDefined();
    expect(operatorDocs["filtering_customkernel"].parameters.length).toBeGreaterThanOrEqual(4);
  });
});
