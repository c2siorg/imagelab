import { beforeEach, describe, expect, it } from "vitest";
import { useMacroStore } from "../../store/useMacroStore";
import { findDependentMacros } from "../macroDependencies";

describe("findDependentMacros", () => {
  beforeEach(() => {
    useMacroStore.setState({
      macros: [
        { id: "child", name: "Child", graph: { nodes: [], edges: [] } },
        {
          id: "parent",
          name: "Parent",
          graph: {
            nodes: [{ id: "use-child", type: "macro_child", params: { blur__kernel: 5 } }],
            edges: [],
          },
        },
        {
          id: "unrelated",
          name: "Unrelated",
          graph: {
            nodes: [{ id: "use-child", type: "macro_child", params: { threshold__kernel: 3 } }],
            edges: [],
          },
        },
      ],
    });
  });

  it("matches only the exact serialized exposed-field key", () => {
    expect(findDependentMacros("child", ["blur__kernel"]).map((macro) => macro.id)).toEqual([
      "parent",
    ]);
  });

  it("returns no dependents for an unrelated field", () => {
    expect(findDependentMacros("child", ["blur__sigma"])).toEqual([]);
  });

  it("finds dependents nested inside macro_if_else, macro_blend, and deeply nested branches", () => {
    useMacroStore.setState({
      macros: [
        { id: "child", name: "Child", graph: { nodes: [], edges: [] } },
        {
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
                    nodes: [{ id: "use-child", type: "macro_child", params: { blur__kernel: 5 } }],
                    edges: [],
                  },
                },
              },
            ],
            edges: [],
          },
        },
        {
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
                            nodes: [
                              { id: "use-child", op: "macro_child", params: { blur__kernel: 7 } },
                            ],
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
        },
        {
          id: "legacy-array",
          name: "Legacy Array",
          graph: {
            nodes: [
              {
                id: "cond",
                type: "macro_if_else",
                branches: {
                  then: [
                    { id: "use-child", type: "macro_child", params: { blur__kernel: 3 } },
                  ] as unknown as { nodes: []; edges: [] },
                },
              },
            ],
            edges: [],
          },
        },
        {
          id: "unrelated-branch",
          name: "Unrelated Branch",
          graph: {
            nodes: [
              {
                id: "cond",
                type: "macro_if_else",
                branches: {
                  then: {
                    nodes: [
                      { id: "use-child", type: "macro_child", params: { threshold__kernel: 3 } },
                    ],
                    edges: [],
                  },
                },
              },
            ],
            edges: [],
          },
        },
      ],
    });

    expect(findDependentMacros("child", ["blur__kernel"]).map((macro) => macro.id)).toEqual([
      "in-else",
      "deep-blend",
      "legacy-array",
    ]);
    expect(findDependentMacros("child", ["blur__sigma"])).toEqual([]);
  });
});
