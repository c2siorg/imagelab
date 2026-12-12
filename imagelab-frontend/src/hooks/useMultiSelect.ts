import { useEffect, useRef, useState } from "react";
import * as Blockly from "blockly";

const SELECTED_CLASS = "imagelab-multi-selected";

/**
 * Shift/Ctrl/Cmd-click multi-selection for workspace blocks.
 * Turned off while `enabled` is false (e.g. during the macro "Select Range" picker).
 */
export function useMultiSelect(workspace: Blockly.WorkspaceSvg | null, enabled: boolean) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const modifierHeld = useRef(false);

  // Show an outline on every selected block
  useEffect(() => {
    if (!workspace?.rendered) return;
    for (const block of workspace.getAllBlocks(false)) {
      block.getSvgRoot().classList.toggle(SELECTED_CLASS, selectedIds.includes(block.id));
    }
  }, [workspace, selectedIds]);

  useEffect(() => {
    // Headless workspaces (e.g. in tests) have no SVG to listen on or outline
    if (!workspace?.rendered || !enabled) return;

    // Blockly's CLICK event does not say which keys were held, so remember it on pointerdown
    const svg = workspace.getParentSvg();
    const onPointerDown = (e: PointerEvent) => {
      modifierHeld.current = e.shiftKey || e.ctrlKey || e.metaKey;
    };
    svg.addEventListener("pointerdown", onPointerDown, true);

    const listener = (event: Blockly.Events.Abstract) => {
      if (event.type === Blockly.Events.CLICK) {
        const click = event as Blockly.Events.Click;
        if (!click.blockId || !modifierHeld.current) {
          // Plain click or click on empty canvas: clear the multi-selection
          setSelectedIds([]);
          return;
        }
        const id = click.blockId;
        setSelectedIds((prev) =>
          prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
        );
      } else if (event.type === Blockly.Events.BLOCK_DELETE) {
        const gone = new Set((event as Blockly.Events.BlockDelete).ids ?? []);
        setSelectedIds((prev) => prev.filter((id) => !gone.has(id)));
      }
    };
    workspace.addChangeListener(listener);

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedIds([]);
    };
    window.addEventListener("keydown", onKeyDown);

    return () => {
      svg.removeEventListener("pointerdown", onPointerDown, true);
      workspace.removeChangeListener(listener);
      window.removeEventListener("keydown", onKeyDown);
      // Clear the selection when turned off (e.g. the range picker starts) or the workspace changes
      setSelectedIds([]);
    };
  }, [workspace, enabled]);

  return selectedIds;
}
