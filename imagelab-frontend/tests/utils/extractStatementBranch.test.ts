// @vitest-environment jsdom
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import {
  extractMacroGraph,
  extractWorkspaceGraph,
  getBlocksBetween,
  getSelectedBlocksFromBlock,
} from "../../src/utils/extractMacroGraph";
import { validatePipelineGraph } from "../../src/utils/validatePipelineGraph";

let workspace: Blockly.Workspace;

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

afterEach(() => workspace.dispose());

/** Read Image -> control block, with Apply Borders + a border block in one branch. */
function buildWorkspace(control: string, input: string, otherInput: string, border: string) {
  workspace = new Blockly.Workspace();
  const read = workspace.newBlock("basic_readimage");
  const controlBlock = workspace.newBlock(control);
  const applyBorders = workspace.newBlock("thresholding_applyborders");
  const borderBlock = workspace.newBlock(border);
  const other = workspace.newBlock("imageconversions_invertimage");

  read.nextConnection!.connect(controlBlock.previousConnection!);
  controlBlock.getInput(input)!.connection!.connect(applyBorders.previousConnection!);
  controlBlock.getInput(otherInput)!.connection!.connect(other.previousConnection!);
  applyBorders.getInput("border")!.connection!.connect(borderBlock.outputConnection!);
  return borderBlock;
}

describe("value blocks inside control flow branches", () => {
  it.each([
    ["macro_if_else", "IF_BRANCH", "ELSE_BRANCH", "then"],
    ["macro_if_else", "ELSE_BRANCH", "IF_BRANCH", "else"],
    ["macro_blend", "OP1", "OP2", "left"],
    ["macro_blend", "OP2", "OP1", "right"],
  ])("keeps the border settings in %s %s", (control, input, otherInput, branch) => {
    const border = buildWorkspace(control, input, otherInput, "border_for_all");
    border.setFieldValue(20, "border_all_sides");
    border.setFieldValue("REFLECT", "border_type");

    const graph = extractWorkspaceGraph(workspace as Blockly.WorkspaceSvg);

    const node = graph.nodes[1].branches![branch].nodes[0];
    expect(node.type).toBe("thresholding_applyborders");
    expect(node.params).toEqual({ border_all_sides: 20, border_type: "REFLECT" });
    expect(validatePipelineGraph(graph).warnings).toEqual([]);
  });

  it("keeps all four sides of a per-side border", () => {
    const border = buildWorkspace("macro_if_else", "IF_BRANCH", "ELSE_BRANCH", "border_each_side");
    border.setFieldValue(1, "borderTop");
    border.setFieldValue(3, "borderLeft");
    border.setFieldValue(4, "borderRight");
    border.setFieldValue(5, "borderBottom");

    const graph = extractWorkspaceGraph(workspace as Blockly.WorkspaceSvg);

    expect(graph.nodes[1].branches!.then.nodes[0].params).toEqual({
      borderTop: 1,
      borderLeft: 3,
      borderRight: 4,
      borderBottom: 5,
      border_type: "CONSTANT",
    });
  });
});

describe("empty control flow branches in a real Blockly workspace", () => {
  it.each([
    ["macro_if_else", "IF_BRANCH", "then", "else"],
    ["macro_if_else", "ELSE_BRANCH", "else", "then"],
    ["macro_blend", "OP1", "left", "right"],
    ["macro_blend", "OP2", "right", "left"],
  ])(
    "serializes empty branch as an empty graph for %s with only %s connected",
    (control, populatedInput, populatedBranch, emptyBranch) => {
      workspace = new Blockly.Workspace();
      const read = workspace.newBlock("basic_readimage");
      const controlBlock = workspace.newBlock(control);
      const invert = workspace.newBlock("imageconversions_invertimage");

      read.nextConnection!.connect(controlBlock.previousConnection!);
      controlBlock.getInput(populatedInput)!.connection!.connect(invert.previousConnection!);

      const graph = extractWorkspaceGraph(workspace as Blockly.WorkspaceSvg);
      const branches = graph.nodes[1].branches!;

      expect(branches[populatedBranch].nodes.map((n) => n.type)).toEqual([
        "imageconversions_invertimage",
      ]);
      expect(branches[emptyBranch]).toEqual({ nodes: [], edges: [] });
      expect(validatePipelineGraph(graph)).toMatchObject({ valid: true, warnings: [] });
    },
  );

  it("serializes both branches as empty graphs when macro_if_else has no branch blocks", () => {
    workspace = new Blockly.Workspace();
    const read = workspace.newBlock("basic_readimage");
    const ifElse = workspace.newBlock("macro_if_else");

    read.nextConnection!.connect(ifElse.previousConnection!);

    const graph = extractWorkspaceGraph(workspace as Blockly.WorkspaceSvg);

    expect(graph.nodes[1].branches).toEqual({
      then: { nodes: [], edges: [] },
      else: { nodes: [], edges: [] },
    });
    expect(validatePipelineGraph(graph)).toMatchObject({ valid: true, warnings: [] });
  });

  it("serializes empty sub-branches on nested control flow blocks", () => {
    workspace = new Blockly.Workspace();
    const read = workspace.newBlock("basic_readimage");
    const outerBlend = workspace.newBlock("macro_blend");
    const innerIfElse = workspace.newBlock("macro_if_else");
    const invert = workspace.newBlock("imageconversions_invertimage");

    read.nextConnection!.connect(outerBlend.previousConnection!);
    outerBlend.getInput("OP1")!.connection!.connect(innerIfElse.previousConnection!);
    innerIfElse.getInput("IF_BRANCH")!.connection!.connect(invert.previousConnection!);

    const graph = extractWorkspaceGraph(workspace as Blockly.WorkspaceSvg);
    const outerBranches = graph.nodes[1].branches!;

    expect(outerBranches.right).toEqual({ nodes: [], edges: [] });
    expect(outerBranches.left.nodes[0].branches!.then.nodes.map((n) => n.type)).toEqual([
      "imageconversions_invertimage",
    ]);
    expect(outerBranches.left.nodes[0].branches!.else).toEqual({ nodes: [], edges: [] });
    expect(validatePipelineGraph(graph)).toMatchObject({ valid: true, warnings: [] });
  });
});

describe("Create Macro selection with value and control-flow blocks", () => {
  it("excludes attached border value block from getSelectedBlocksFromBlock", () => {
    workspace = new Blockly.Workspace();
    const applyBorders = workspace.newBlock("thresholding_applyborders", "apply-1");
    const border = workspace.newBlock("border_for_all", "border-1");
    border.setFieldValue(20, "border_all_sides");
    border.setFieldValue("REFLECT", "border_type");
    applyBorders.getInput("border")!.connection!.connect(border.outputConnection!);

    const selected = getSelectedBlocksFromBlock(applyBorders);
    expect(selected.map((b) => b.id)).toEqual(["apply-1"]);
  });

  it("merges attached border settings into params for getBlocksBetween range macros", () => {
    workspace = new Blockly.Workspace();
    const blur = workspace.newBlock("blurring_applyblur", "blur-1");
    const applyBorders = workspace.newBlock("thresholding_applyborders", "apply-1");
    const border = workspace.newBlock("border_for_all", "border-1");
    border.setFieldValue(15, "border_all_sides");
    border.setFieldValue("REPLICATE", "border_type");
    blur.nextConnection!.connect(applyBorders.previousConnection!);
    applyBorders.getInput("border")!.connection!.connect(border.outputConnection!);

    const selected = getBlocksBetween(blur, applyBorders);
    expect(selected.map((b) => b.id)).toEqual(["blur-1", "apply-1"]);

    const graph = extractMacroGraph(selected);
    expect(graph.nodes).toHaveLength(2);
    expect(graph.nodes[1]).toMatchObject({
      id: "apply-1",
      type: "thresholding_applyborders",
      params: { border_all_sides: 15, border_type: "REPLICATE" },
    });
    expect(graph.edges).toEqual([{ from: "blur-1", to: "apply-1" }]);
  });

  it.each([
    ["macro_if_else", "IF_BRANCH", "then", "else"],
    ["macro_blend", "OP1", "left", "right"],
  ])(
    "keeps multi-block %s branch nested without creating a cycle when selected for a macro",
    (controlType, inputName, branchName, emptyBranchName) => {
      workspace = new Blockly.Workspace();
      const control = workspace.newBlock(controlType, "ctrl-1");
      const first = workspace.newBlock("imageconversions_invertimage", "step-1");
      const second = workspace.newBlock("blurring_applyblur", "step-2");
      const after = workspace.newBlock("geometric_reflectimage", "after-1");

      control.getInput(inputName)!.connection!.connect(first.previousConnection!);
      first.nextConnection!.connect(second.previousConnection!);
      control.nextConnection!.connect(after.previousConnection!);

      const selected = getSelectedBlocksFromBlock(control);
      expect(selected.map((b) => b.id)).toEqual(["ctrl-1", "after-1"]);

      const graph = extractMacroGraph(selected);
      expect(graph.nodes.map((n) => n.id)).toEqual(["ctrl-1", "after-1"]);
      expect(graph.edges).toEqual([{ from: "ctrl-1", to: "after-1" }]);
      expect(graph.nodes[0].branches![branchName].nodes.map((n) => n.id)).toEqual([
        "step-1",
        "step-2",
      ]);
      expect(graph.nodes[0].branches![branchName].edges).toEqual([
        { from: "step-1", to: "step-2" },
      ]);
      expect(graph.nodes[0].branches![emptyBranchName]).toEqual({ nodes: [], edges: [] });
    },
  );
});
