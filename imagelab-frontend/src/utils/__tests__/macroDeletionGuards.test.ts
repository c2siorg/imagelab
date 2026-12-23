import { describe, expect, it } from "vitest";
import type { MacroDefinition, PipelineGraph } from "../../types/macro";
import { getMacroDependents, safeDeleteMacro } from "../macroDeletionGuards";

describe("macroDeletionGuards nested branches", () => {
  const child: MacroDefinition = {
    id: "child",
    name: "Child",
    graph: { nodes: [], edges: [] },
  };

  it("detects dependents inside macro_if_else, macro_blend, deeply nested, and legacy array branches", () => {
    const inElse: MacroDefinition = {
      id: "in-else",
      name: "In Else",
      graph: {
        nodes: [
          {
            id: "cond",
            type: "macro_if_else",
            branches: {
              then: { nodes: [], edges: [] },
              else: {
                nodes: [{ id: "use-child", type: "macro_child" }],
                edges: [],
              },
            },
          },
        ],
        edges: [],
      },
    };
    const deepBlend: MacroDefinition = {
      id: "deep-blend",
      name: "Deep Blend",
      graph: {
        nodes: [
          {
            id: "blend",
            type: "macro_blend",
            branches: {
              left: {
                nodes: [
                  {
                    id: "inner-cond",
                    type: "macro_if_else",
                    branches: {
                      then: {
                        nodes: [{ id: "use-child", op: "macro_child" }],
                        edges: [],
                      },
                      else: { nodes: [], edges: [] },
                    },
                  },
                ],
                edges: [],
              },
              right: { nodes: [], edges: [] },
            },
          },
        ],
        edges: [],
      },
    };
    const legacyArray: MacroDefinition = {
      id: "legacy-array",
      name: "Legacy Array",
      graph: {
        nodes: [
          {
            id: "cond",
            type: "macro_if_else",
            branches: {
              then: [{ id: "use-child", type: "macro_child" }] as unknown as PipelineGraph,
            },
          },
        ],
        edges: [],
      },
    };
    const unrelated: MacroDefinition = {
      id: "unrelated",
      name: "Unrelated",
      graph: {
        nodes: [
          {
            id: "cond",
            type: "macro_if_else",
            branches: {
              then: {
                nodes: [{ id: "other", type: "macro_other" }],
                edges: [],
              },
              malformed: null as unknown as PipelineGraph,
            },
          },
        ],
        edges: [],
      },
    };

    const all = [child, inElse, deepBlend, legacyArray, unrelated];
    expect(getMacroDependents("child", all).map((macro) => macro.id)).toEqual([
      "in-else",
      "deep-blend",
      "legacy-array",
    ]);

    const result = safeDeleteMacro(null, "child", all);
    expect(result.canDelete).toBe(false);
    expect(result.dependentMacros?.map((macro) => macro.id)).toEqual([
      "in-else",
      "deep-blend",
      "legacy-array",
    ]);
  });

  it("ignores self-references and unrelated macros inside branches", () => {
    const selfRef: MacroDefinition = {
      id: "child",
      name: "Child",
      graph: {
        nodes: [
          {
            id: "cond",
            type: "macro_if_else",
            branches: {
              then: { nodes: [{ id: "self", type: "macro_child" }], edges: [] },
            },
          },
        ],
        edges: [],
      },
    };

    expect(getMacroDependents("child", [selfRef])).toEqual([]);
    expect(safeDeleteMacro(null, "child", [selfRef])).toEqual({ canDelete: true });
  });
});
