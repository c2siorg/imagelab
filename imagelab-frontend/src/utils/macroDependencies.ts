import { useMacroStore } from "../store/useMacroStore";
import type { GraphNode, MacroDefinition } from "../types/macro";

function matchesAnyNode(nodes: unknown, predicate: (node: GraphNode) => boolean): boolean {
  if (!Array.isArray(nodes)) return false;
  return nodes.some((node: GraphNode) => {
    if (predicate(node)) return true;
    if (!node.branches) return false;
    return Object.values(node.branches).some((branch: unknown) => {
      if (Array.isArray(branch)) return matchesAnyNode(branch, predicate);
      if (branch && typeof branch === "object" && "nodes" in branch) {
        return matchesAnyNode(branch.nodes, predicate);
      }
      return false;
    });
  });
}

/**
 * Finds saved macros that bind one of a target macro's serialized exposed
 * field keys (for example, `blur_1__kernelSize`).
 */
export function findDependentMacros(
  targetMacroId: string,
  unexposedParamNames: string[],
): MacroDefinition[] {
  const removedKeys = new Set(unexposedParamNames);
  if (removedKeys.size === 0) return [];

  return useMacroStore.getState().macros.filter(
    (macro) =>
      macro.id !== targetMacroId &&
      matchesAnyNode(macro.graph.nodes, (node) => {
        if ((node.type ?? node.op) !== `macro_${targetMacroId}`) return false;
        return Object.keys(node.params ?? {}).some((fieldKey) => removedKeys.has(fieldKey));
      }),
  );
}
