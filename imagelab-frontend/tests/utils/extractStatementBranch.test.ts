// @vitest-environment jsdom
import * as Blockly from "blockly";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import { extractWorkspaceGraph } from "../../src/utils/extractMacroGraph";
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
