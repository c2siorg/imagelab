import * as Blockly from "blockly";

export interface Point {
  x: number;
  y: number;
}

/** Normalize any two drag corners into a Blockly workspace Rect. */
export function normalizeMarqueeRect(start: Point, end: Point): Blockly.utils.Rect {
  return new Blockly.utils.Rect(
    Math.min(start.y, end.y),
    Math.max(start.y, end.y),
    Math.min(start.x, end.x),
    Math.max(start.x, end.x),
  );
}

function getBlockOwnRect(block: Blockly.BlockSvg): Blockly.utils.Rect | null {
  if (typeof block.getBoundingRectangleWithoutChildren === "function") {
    return block.getBoundingRectangleWithoutChildren();
  }
  if (typeof block.getBoundingRectangle === "function") {
    return block.getBoundingRectangle();
  }
  return null;
}

/** Return IDs of rendered workspace blocks whose own bounds intersect `marqueeRect`. */
export function findIntersectingBlockIds(
  blocks: Blockly.BlockSvg[],
  marqueeRect: Blockly.utils.Rect,
): string[] {
  const matched: string[] = [];
  for (const block of blocks) {
    if (block.isInsertionMarker?.() || block.isInFlyout) continue;
    const rect = getBlockOwnRect(block);
    if (rect && rect.intersects(marqueeRect)) {
      matched.push(block.id);
    }
  }
  return matched;
}

/**
 * Return the minimal subset of selected blocks that must be moved explicitly
 * after `draggedBlock` was dragged, avoiding double-moving connected descendants.
 */
export function getIndependentMoveRoots(
  workspace: Blockly.Workspace,
  selectedIds: readonly string[],
  draggedBlock: Blockly.Block,
): Blockly.Block[] {
  const selectedSet = new Set(selectedIds);
  const draggedDescendants = new Set(draggedBlock.getDescendants(false).map((b) => b.id));
  const draggedAncestors = new Set<string>();
  let ancestor = draggedBlock.getParent();
  while (ancestor) {
    draggedAncestors.add(ancestor.id);
    ancestor = ancestor.getParent();
  }
  const roots: Blockly.Block[] = [];

  for (const id of selectedSet) {
    if (draggedDescendants.has(id) || draggedAncestors.has(id)) continue;
    const block = workspace.getBlockById(id);
    if (!block || block.isDeadOrDying?.() || !block.isMovable()) continue;

    // Skip blocks whose ancestor is also being moved as part of the selection.
    let hasSelectedAncestor = false;
    let parent = block.getParent();
    while (parent) {
      if (selectedSet.has(parent.id) && !draggedDescendants.has(parent.id)) {
        hasSelectedAncestor = true;
        break;
      }
      parent = parent.getParent();
    }
    if (!hasSelectedAncestor) {
      roots.push(block);
    }
  }

  return roots;
}

/**
 * Move all other independent selected blocks by `(dx, dy)` in a single undo group.
 */
export function applyBatchMove(
  workspace: Blockly.Workspace,
  selectedIds: readonly string[],
  draggedBlock: Blockly.Block,
  dx: number,
  dy: number,
  groupId?: string,
): void {
  if (dx === 0 && dy === 0) return;

  const roots = getIndependentMoveRoots(workspace, selectedIds, draggedBlock);
  if (roots.length === 0) return;

  const prevGroup = Blockly.Events.getGroup();
  Blockly.Events.setGroup(groupId || true);
  try {
    for (const root of roots) {
      // Top-level moveBy throws if a block still has an unselected parent.
      if (root.getParent()) {
        root.unplug(false);
      }
      root.moveBy(dx, dy, ["drag"]);
    }
  } finally {
    Blockly.Events.setGroup(prevGroup);
  }
}
