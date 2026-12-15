import { describe, expect, it } from "vitest";
import type * as Blockly from "blockly";
import {
  extractExposedParamCandidates,
  extractMacroGraph,
  getSelectedBlocks,
  hasMacroCycle,
} from "../extractMacroGraph";
import { extractExecutableGraph } from "../../hooks/usePipeline";
import { useMacroStore } from "../../store/useMacroStore";
import { validatePipelineGraph } from "../validatePipelineGraph";

const INPUT_TYPE_VALUE = 1;

type MockField = {
  name?: string;
  getValue: () => unknown;
};

type MockInput = {
  name?: string;
  fieldRow: MockField[];
  type: number;
  connection: { targetBlock: () => MockBlock | null };
};

type MockBlock = {
  id: string;
  type: string;
  inputList: MockInput[];
  getNextBlock: () => MockBlock | null;
  getDescendants?: (ordered?: boolean) => MockBlock[];
};

function createMockField(name?: string, value?: unknown): MockField {
  return { name, getValue: () => value };
}

function createMockInput(
  name?: string,
  fieldRow: MockField[] = [],
  opts?: { type?: number; connected?: MockBlock | null },
): MockInput {
  return {
    name,
    fieldRow,
    type: opts?.type ?? 0,
    connection: { targetBlock: () => opts?.connected ?? null },
  };
}

function createMockBlock(
  id: string,
  type: string,
  inputList: MockInput[] = [],
  next: MockBlock | null = null,
): MockBlock {
  const block: MockBlock = {
    id,
    type,
    inputList,
    getNextBlock: () => next,
  };
  block.getDescendants = () => {
    const list: MockBlock[] = [block];
    let curr = next;
    while (curr) {
      list.push(curr);
      curr = curr.getNextBlock();
    }
    return list;
  };
  return block;
}

describe("extractMacroGraph", () => {
  it("throws an error when selecting fewer than two blocks", () => {
    const b1 = createMockBlock("b1", "filtering_blur") as unknown as Blockly.Block;
    expect(() => extractMacroGraph([])).toThrow(
      "At least two blocks must be selected to create a macro",
    );
    expect(() => extractMacroGraph([b1])).toThrow(
      "At least two blocks must be selected to create a macro",
    );
  });

  it("extracts a valid linear chain of connected blocks", () => {
    const b2 = createMockBlock("b2", "filtering_cannyedge", [
      createMockInput(undefined, [createMockField("threshold1", 100)]),
    ]);

    const b1 = createMockBlock(
      "b1",
      "filtering_gaussianblur",
      [createMockInput(undefined, [createMockField("kernel_size", 5)])],
      b2,
    ) as unknown as Blockly.Block;

    const selected = [b1, b2 as unknown as Blockly.Block];
    const graph = extractMacroGraph(selected);

    expect(graph.nodes).toHaveLength(2);
    expect(graph.nodes[0]).toEqual({
      id: "b1",
      type: "filtering_gaussianblur",
      op: "filtering_gaussianblur",
      params: { kernel_size: 5 },
    });
    expect(graph.nodes[1]).toEqual({
      id: "b2",
      type: "filtering_cannyedge",
      op: "filtering_cannyedge",
      params: { threshold1: 100 },
    });

    expect(graph.edges).toHaveLength(1);
    expect(graph.edges[0]).toEqual({
      from: "b1",
      to: "b2",
    });
  });

  it("extracts multi-input / split value connection edges", () => {
    const sourceBlock = createMockBlock("src1", "image_source", [
      createMockInput(undefined, [createMockField("src_val", "active")]),
    ]);

    const targetBlock = createMockBlock("tgt1", "blend_images", [
      createMockInput("image", [], { type: INPUT_TYPE_VALUE, connected: sourceBlock }),
      createMockInput(undefined, [createMockField("alpha", 0.5)]),
    ]);

    const selected = [
      sourceBlock as unknown as Blockly.Block,
      targetBlock as unknown as Blockly.Block,
    ];
    const graph = extractMacroGraph(selected);

    expect(graph.nodes).toHaveLength(2);
    expect(graph.edges).toHaveLength(1);
    expect(graph.edges[0]).toEqual({
      from: "src1",
      to: "tgt1",
      input_port: "image",
    });
  });

  it("throws error on disconnected / floating block selections", () => {
    const b1 = createMockBlock("b1", "filtering_gaussianblur") as unknown as Blockly.Block;
    const b2 = createMockBlock("b2", "filtering_cannyedge") as unknown as Blockly.Block;

    expect(() => extractMacroGraph([b1, b2])).toThrow(
      "Selection contains floating/unconnected blocks",
    );
  });

  it("extracts candidate exposed parameters correctly", () => {
    const b1 = createMockBlock("b1", "filtering_gaussianblur", [
      createMockInput(undefined, [createMockField("kernel_size", 5)]),
    ]) as unknown as Blockly.Block;

    const b2 = createMockBlock("b2", "filtering_cannyedge", [
      createMockInput(undefined, [createMockField("low", 10), createMockField("high", 20)]),
    ]) as unknown as Blockly.Block;

    const candidates = extractExposedParamCandidates([b1, b2]);

    expect(candidates).toHaveLength(3);
    expect(candidates[0]).toEqual({
      blockId: "b1",
      blockType: "filtering_gaussianblur",
      paramName: "kernel_size",
      label: "kernel_size (Gaussianblur)",
      defaultValue: 5,
    });
    expect(candidates[1].paramName).toBe("low");
    expect(candidates[2].paramName).toBe("high");
  });

  it("excludes Read Image blocks and static UI fields from macro data", () => {
    const b2 = createMockBlock("b2", "canny") as unknown as Blockly.Block;
    const b1 = createMockBlock(
      "b1",
      "blur",
      [
        createMockInput(undefined, [
          createMockField("kernel", 5),
          createMockField("MACRO_NAME", "Blur"),
        ]),
      ],
      b2 as unknown as MockBlock,
    ) as unknown as Blockly.Block;
    const read = createMockBlock(
      "read",
      "basic_readimage",
      [],
      b1 as unknown as MockBlock,
    ) as unknown as Blockly.Block;

    expect(extractMacroGraph([read, b1, b2]).nodes.map((node) => node.id)).toEqual(["b1", "b2"]);
    expect(extractExposedParamCandidates([read, b1, b2])).toHaveLength(1);
  });

  it("cleans nested macro parameter labels", () => {
    const nested = createMockBlock("nested", "macro-child", [
      createMockInput(undefined, [createMockField("|PB=inner__filterSize", 5)]),
    ]) as unknown as Blockly.Block;

    expect(extractExposedParamCandidates([nested])[0].label).toBe("filterSize (macro-child)");
  });

  it("detects direct and transitive saved macro cycles", () => {
    useMacroStore.setState({
      macros: [
        { id: "a", name: "A", graph: { nodes: [{ id: "b", type: "macro_b" }], edges: [] } },
        { id: "b", name: "B", graph: { nodes: [{ id: "a", type: "macro_a" }], edges: [] } },
      ],
    });
    const selected = createMockBlock("selected", "macro_a") as unknown as Blockly.Block;

    expect(hasMacroCycle("a", [selected])).toBe(true);
    expect(hasMacroCycle("missing", [selected])).toBe(true);

    useMacroStore.setState({
      macros: [
        { id: "a", name: "A", graph: { nodes: [{ id: "b", type: "macro_b" }], edges: [] } },
        { id: "b", name: "B", graph: { nodes: [], edges: [] } },
      ],
    });
    expect(hasMacroCycle("a", [selected])).toBe(false);
  });

  it("gets selected blocks and descendants from workspace", () => {
    const mockWs = {} as unknown as Blockly.WorkspaceSvg;

    expect(getSelectedBlocks(null)).toEqual([]);
    expect(getSelectedBlocks(mockWs)).toEqual([]);
  });

  it("counts only blocks in the executable graph when floating blocks are present", () => {
    const operation = createMockBlock("operation", "blurring_applyblur");
    const readImage = createMockBlock("read", "basic_readimage", [], operation);
    const floating = createMockBlock("floating", "filtering_gaussianblur");
    const workspace = {
      getTopBlocks: () => [readImage, floating],
    } as unknown as Blockly.WorkspaceSvg;

    const graph = extractExecutableGraph(workspace);

    expect(graph.nodes.map((node) => node.id)).toEqual(["read", "operation"]);
    expect(graph.nodes).toHaveLength(2);
  });

  it("extracts macro_blend block statement branches and parameters cleanly", () => {
    const child1 = createMockBlock("c1", "imageconversions_grayimage");
    const child2 = createMockBlock("c2", "blurring_applyblur");

    const blendBlock = createMockBlock("blend1", "macro_blend", [
      createMockInput(undefined, [createMockField("alpha", 0.7)]),
      createMockInput("OP1", [], { type: 3, connected: child1 }),
      createMockInput("OP2", [], { type: 3, connected: child2 }),
    ]);

    const downstreamBlock = createMockBlock("down1", "filtering_cannyedge");
    (blendBlock as unknown as { getNextBlock: () => MockBlock | null }).getNextBlock = () =>
      downstreamBlock;

    const graph = extractMacroGraph([
      blendBlock as unknown as Blockly.Block,
      downstreamBlock as unknown as Blockly.Block,
    ]);

    expect(graph.nodes).toHaveLength(2);

    const blendNode = graph.nodes[0];
    expect(blendNode?.type).toBe("macro_blend");
    expect(blendNode?.params?.alpha).toBe(0.7);

    expect(blendNode?.branches).toBeDefined();
    expect(blendNode?.branches?.left).toBeDefined();
    expect(blendNode?.branches?.right).toBeDefined();
    expect(blendNode?.branches?.left?.nodes[0]?.type).toBe("imageconversions_grayimage");
    expect(blendNode?.branches?.right?.nodes[0]?.type).toBe("blurring_applyblur");
  });

  it("extracts macro_if_else block statement branches and parameters cleanly", () => {
    const ifChild = createMockBlock("ic1", "imageconversions_grayimage");
    const elseChild = createMockBlock("ec1", "blurring_applyblur");

    const ifElseBlock = createMockBlock("ifelse1", "macro_if_else", [
      createMockInput(undefined, [
        createMockField("metric", "mean_brightness"),
        createMockField("comparator", ">"),
        createMockField("threshold", 128),
      ]),
      createMockInput("IF_BRANCH", [], { type: 3, connected: ifChild }),
      createMockInput("ELSE_BRANCH", [], { type: 3, connected: elseChild }),
    ]);

    const downstreamBlock = createMockBlock("down2", "filtering_cannyedge");
    (ifElseBlock as unknown as { getNextBlock: () => MockBlock | null }).getNextBlock = () =>
      downstreamBlock;

    const graph = extractMacroGraph([
      ifElseBlock as unknown as Blockly.Block,
      downstreamBlock as unknown as Blockly.Block,
    ]);

    expect(graph.nodes).toHaveLength(2);
    expect(graph.nodes[0]!.type).toBe("macro_if_else");
    expect(graph.nodes[0]!.params!.metric).toBe("mean_brightness");
    expect(graph.nodes[0]!.params!.comparator).toBe(">");
    expect(graph.nodes[0]!.params!.threshold).toBe(128);
    expect(graph.nodes[0]!.branches).toBeDefined();
    expect(graph.nodes[0]!.branches!.then).toBeDefined();
    expect(graph.nodes[0]!.branches!.else).toBeDefined();
  });

  it.each([
    ["empty Else", "IF_BRANCH", "ELSE_BRANCH", "then", "else"],
    ["empty Then", "ELSE_BRANCH", "IF_BRANCH", "else", "then"],
  ])(
    "serializes empty branch as an empty graph for macro_if_else with %s",
    (_label, populatedInput, emptyInput, populatedBranch, emptyBranch) => {
      const op = createMockBlock("op1", "imageconversions_invertimage");
      const ifElse = createMockBlock("ifelse1", "macro_if_else", [
        createMockInput(populatedInput, [], { type: 3, connected: op }),
        createMockInput(emptyInput, [], { type: 3, connected: null }),
      ]);
      const read = createMockBlock("read", "basic_readimage", [], ifElse);
      const mockWs = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

      const graph = extractExecutableGraph(mockWs);
      const branches = graph.nodes[1]!.branches!;

      expect(branches[populatedBranch]!.nodes.map((n) => n.type)).toEqual([
        "imageconversions_invertimage",
      ]);
      expect(branches[emptyBranch]).toEqual({ nodes: [], edges: [] });
      expect(validatePipelineGraph(graph, 3)).toMatchObject({ valid: true, warnings: [] });
    },
  );

  it("serializes both branches as empty graphs when macro_if_else has no branch blocks", () => {
    const ifElse = createMockBlock("ifelse_empty", "macro_if_else", [
      createMockInput("IF_BRANCH", [], { type: 3, connected: null }),
      createMockInput("ELSE_BRANCH", [], { type: 3, connected: null }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], ifElse);
    const mockWs = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const graph = extractExecutableGraph(mockWs);

    expect(graph.nodes[1]!.branches).toEqual({
      then: { nodes: [], edges: [] },
      else: { nodes: [], edges: [] },
    });
    expect(validatePipelineGraph(graph, 3)).toMatchObject({ valid: true, warnings: [] });
  });

  it.each([
    ["empty OP2", "OP1", "OP2", "left", "right"],
    ["empty OP1", "OP2", "OP1", "right", "left"],
  ])(
    "serializes empty branch as an empty graph for macro_blend with %s",
    (_label, populatedInput, emptyInput, populatedBranch, emptyBranch) => {
      const op = createMockBlock("op1", "imageconversions_invertimage");
      const blend = createMockBlock("blend1", "macro_blend", [
        createMockInput(undefined, [createMockField("alpha", 0.5)]),
        createMockInput(populatedInput, [], { type: 3, connected: op }),
        createMockInput(emptyInput, [], { type: 3, connected: null }),
      ]);
      const read = createMockBlock("read", "basic_readimage", [], blend);
      const mockWs = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

      const graph = extractExecutableGraph(mockWs);
      const branches = graph.nodes[1]!.branches!;

      expect(branches[populatedBranch]!.nodes.map((n) => n.type)).toEqual([
        "imageconversions_invertimage",
      ]);
      expect(branches[emptyBranch]).toEqual({ nodes: [], edges: [] });
      expect(validatePipelineGraph(graph, 3)).toMatchObject({ valid: true, warnings: [] });
    },
  );

  it("serializes empty sub-branches inside nested control-flow blocks", () => {
    const innerInvert = createMockBlock("inner_inv", "imageconversions_invertimage");
    const nestedIfElse = createMockBlock("nested_if", "macro_if_else", [
      createMockInput("IF_BRANCH", [], { type: 3, connected: innerInvert }),
      createMockInput("ELSE_BRANCH", [], { type: 3, connected: null }),
    ]);
    const outerBlend = createMockBlock("outer_blend", "macro_blend", [
      createMockInput("OP1", [], { type: 3, connected: nestedIfElse }),
      createMockInput("OP2", [], { type: 3, connected: null }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], outerBlend);
    const mockWs = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const graph = extractExecutableGraph(mockWs);
    const outerBranches = graph.nodes[1]!.branches!;

    expect(outerBranches.right).toEqual({ nodes: [], edges: [] });
    expect(outerBranches.left!.nodes[0]!.branches).toEqual({
      then: {
        nodes: [
          {
            id: "inner_inv",
            type: "imageconversions_invertimage",
            op: "imageconversions_invertimage",
            params: {},
          },
        ],
        edges: [],
      },
      else: { nodes: [], edges: [] },
    });
    expect(validatePipelineGraph(graph, 3)).toMatchObject({ valid: true, warnings: [] });
  });

  it("preserves graph edge mapping when a selected branch block is part of macro selection", () => {
    const branchOp = createMockBlock("branch_op", "imageconversions_invertimage");
    const ifElse = createMockBlock("ifelse_sel", "macro_if_else", [
      createMockInput("IF_BRANCH", [], { type: 3, connected: branchOp }),
      createMockInput("ELSE_BRANCH", [], { type: 3, connected: null }),
    ]);

    const graph = extractMacroGraph([
      ifElse as unknown as Blockly.Block,
      branchOp as unknown as Blockly.Block,
    ]);

    expect(graph.edges).toEqual([{ from: "branch_op", to: "ifelse_sel", input_port: "IF_BRANCH" }]);
    expect(graph.nodes[0]!.branches).toEqual({
      else: { nodes: [], edges: [] },
    });
  });
});

// Marks a mock block as switched off with right-click > Disable Block
function disable(block: MockBlock): MockBlock {
  (block as MockBlock & { isEnabled?: () => boolean }).isEnabled = () => false;
  return block;
}

// A workspace with a Read Image block followed by one block per type (ids b1, b2, ...)
function workspaceWith(...types: string[]) {
  const blocks: MockBlock[] = [];
  let next: MockBlock | null = null;
  for (let i = types.length - 1; i >= 0; i--) {
    next = createMockBlock(`b${i + 1}`, types[i]!, [], next);
    blocks.unshift(next);
  }
  const read = createMockBlock("read", "basic_readimage", [], next);
  const workspace = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;
  return { read, blocks, workspace };
}

function summary(workspace: Blockly.WorkspaceSvg) {
  const graph = extractExecutableGraph(workspace);
  return {
    nodes: graph.nodes.map((node) => node.id),
    edges: graph.edges.map((edge) => `${edge.from}->${edge.to}`),
  };
}

describe("disabled blocks", () => {
  const TYPES = ["geometric_reflectimage", "blurring_applyblur", "filtering_cannyedge"];

  it("runs every block when nothing is disabled", () => {
    const { workspace } = workspaceWith(...TYPES);

    expect(summary(workspace)).toEqual({
      nodes: ["read", "b1", "b2", "b3"],
      edges: ["read->b1", "b1->b2", "b2->b3"],
    });
  });

  it("skips a disabled block in the middle and connects its neighbours", () => {
    const { blocks, workspace } = workspaceWith(...TYPES);
    disable(blocks[1]!);

    expect(summary(workspace)).toEqual({
      nodes: ["read", "b1", "b3"],
      edges: ["read->b1", "b1->b3"],
    });
  });

  it("skips a disabled block at the end", () => {
    const { blocks, workspace } = workspaceWith(...TYPES);
    disable(blocks[2]!);

    expect(summary(workspace)).toEqual({
      nodes: ["read", "b1", "b2"],
      edges: ["read->b1", "b1->b2"],
    });
  });

  it("skips two disabled blocks in a row", () => {
    const { blocks, workspace } = workspaceWith(...TYPES);
    disable(blocks[0]!);
    disable(blocks[1]!);

    expect(summary(workspace)).toEqual({ nodes: ["read", "b3"], edges: ["read->b3"] });
  });

  it("returns an empty pipeline when the Read Image block is disabled", () => {
    const { read, workspace } = workspaceWith(...TYPES);
    disable(read);

    expect(summary(workspace)).toEqual({ nodes: [], edges: [] });
  });

  it("skips a disabled block inside an if/else branch", () => {
    const third = createMockBlock("ic3", "filtering_cannyedge");
    const second = disable(createMockBlock("ic2", "blurring_applyblur", [], third));
    const first = createMockBlock("ic1", "imageconversions_grayimage", [], second);
    const ifElse = createMockBlock("ifelse", "macro_if_else", [
      createMockInput("IF_BRANCH", [], { type: 3, connected: first }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], ifElse);
    const workspace = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const branch = extractExecutableGraph(workspace).nodes[1]!.branches!.then!;

    expect(branch.nodes.map((node) => node.id)).toEqual(["ic1", "ic3"]);
    expect(branch.edges).toEqual([{ from: "ic1", to: "ic3" }]);
  });
});

describe("disabled blocks outside a plain chain", () => {
  it("ignores a disabled border settings block attached to Apply Borders", () => {
    const border = disable(
      createMockBlock("border", "border_for_all", [
        createMockInput(undefined, [createMockField("border_all_sides", 20)]),
      ]),
    );
    const apply = createMockBlock("apply", "thresholding_applyborders", [
      createMockInput("BORDER", [], { type: INPUT_TYPE_VALUE, connected: border }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], apply);
    const workspace = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const node = extractExecutableGraph(workspace).nodes.find((n) => n.id === "apply")!;

    expect(node.params).not.toHaveProperty("border_all_sides");
  });

  it("ignores a disabled border settings block inside a branch", () => {
    const border = disable(
      createMockBlock("border", "border_for_all", [
        createMockInput(undefined, [createMockField("border_all_sides", 20)]),
      ]),
    );
    const apply = createMockBlock("apply", "thresholding_applyborders", [
      createMockInput("BORDER", [], { type: INPUT_TYPE_VALUE, connected: border }),
    ]);
    const ifElse = createMockBlock("ifelse", "macro_if_else", [
      createMockInput("IF_BRANCH", [], { type: 3, connected: apply }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], ifElse);
    const workspace = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const branch = extractExecutableGraph(workspace).nodes[1]!.branches!.then!;

    expect(branch.nodes[0]!.params).not.toHaveProperty("border_all_sides");
  });

  it("treats a block inside a disabled block as disabled", () => {
    const border = createMockBlock("border", "border_for_all", [
      createMockInput(undefined, [createMockField("border_all_sides", 20)]),
    ]);
    (border as MockBlock & { getInheritedDisabled?: () => boolean }).getInheritedDisabled = () =>
      true;
    const apply = createMockBlock("apply", "thresholding_applyborders", [
      createMockInput("BORDER", [], { type: INPUT_TYPE_VALUE, connected: border }),
    ]);
    const read = createMockBlock("read", "basic_readimage", [], apply);
    const workspace = { getTopBlocks: () => [read] } as unknown as Blockly.WorkspaceSvg;

    const node = extractExecutableGraph(workspace).nodes.find((n) => n.id === "apply")!;

    expect(node.params).not.toHaveProperty("border_all_sides");
  });

  it("runs the enabled Read Image stack when another one is disabled", () => {
    const first = disable(
      createMockBlock("read1", "basic_readimage", [], createMockBlock("a", "blurring_applyblur")),
    );
    const second = createMockBlock(
      "read2",
      "basic_readimage",
      [],
      createMockBlock("b", "geometric_reflectimage"),
    );
    const workspace = { getTopBlocks: () => [first, second] } as unknown as Blockly.WorkspaceSvg;

    expect(summary(workspace)).toEqual({ nodes: ["read2", "b"], edges: ["read2->b"] });
  });
});

describe("Create Macro with disabled blocks", () => {
  function chain() {
    const b3 = createMockBlock("b3", "filtering_cannyedge", [
      createMockInput(undefined, [createMockField("threshold1", 100)]),
    ]);
    const b2 = disable(
      createMockBlock(
        "b2",
        "blurring_applyblur",
        [createMockInput(undefined, [createMockField("kernel_size", 5)])],
        b3,
      ),
    );
    const b1 = createMockBlock(
      "b1",
      "geometric_reflectimage",
      [createMockInput(undefined, [createMockField("flip", "X")])],
      b2,
    );
    return [b1, b2, b3] as unknown as Blockly.Block[];
  }

  it("leaves a disabled step out of the macro graph and connects its neighbours", () => {
    const graph = extractMacroGraph(chain());

    expect(graph.nodes.map((node) => node.id)).toEqual(["b1", "b3"]);
    expect(graph.edges).toEqual([{ from: "b1", to: "b3" }]);
  });

  it("does not offer the params of a disabled step for exposing", () => {
    const params = extractExposedParamCandidates(chain());

    expect(params.map((param) => param.blockId)).toEqual(["b1", "b3"]);
  });

  it("refuses a selection with fewer than two enabled blocks", () => {
    const b2 = disable(createMockBlock("b2", "blurring_applyblur"));
    const b1 = createMockBlock("b1", "geometric_reflectimage", [], b2);

    expect(() => extractMacroGraph([b1, b2] as unknown as Blockly.Block[])).toThrow(
      "At least two enabled blocks must be selected to create a macro",
    );
  });
});
