import { useEffect } from "react";
import * as Blockly from "blockly";

interface ShortcutHandlers {
  onRun: () => void;
  onDownload: () => void;
  onUndo: () => void;
  onRedo: () => void;
  workspace: Blockly.WorkspaceSvg | null;
  disabled?: boolean;
  multiSelectedIds?: string[];
  onClearMultiSelect?: () => void;
}

function isTypingInBlockly(): boolean {
  const active = document.activeElement;
  if (!active) return false;
  const tag = active.tagName.toLowerCase();
  // Blockly uses <input> and <textarea> for field editors
  if (tag === "input" || tag === "textarea") return true;
  // contenteditable divs used by some Blockly fields
  if ((active as HTMLElement).isContentEditable) return true;
  return false;
}

export function useKeyboardShortcuts({
  onRun,
  onDownload,
  onUndo,
  onRedo,
  workspace,
  disabled = false,
  multiSelectedIds = [],
  onClearMultiSelect,
}: ShortcutHandlers) {
  useEffect(() => {
    if (disabled) return;

    const handler = (e: KeyboardEvent) => {
      const meta = e.ctrlKey || e.metaKey;

      // Delete/Backspace: remove multi-selected blocks, or the single selected Blockly block (not when typing)
      if ((e.key === "Delete" || e.key === "Backspace") && !isTypingInBlockly()) {
        if (workspace && multiSelectedIds.length > 0) {
          e.preventDefault();
          const selected = Blockly.common.getSelected();
          const ids =
            selected instanceof Blockly.BlockSvg && !multiSelectedIds.includes(selected.id)
              ? [...multiSelectedIds, selected.id]
              : multiSelectedIds;

          const prevGroup = Blockly.Events.getGroup();
          Blockly.Events.setGroup(true);
          try {
            for (const id of ids) {
              const block = workspace.getBlockById(id);
              if (block && !block.isDeadOrDying?.()) {
                block.dispose(true, true);
              }
            }
          } finally {
            Blockly.Events.setGroup(prevGroup);
          }
          onClearMultiSelect?.();
          return;
        }

        if (workspace) {
          const selected = Blockly.common.getSelected();
          if (selected && selected instanceof Blockly.BlockSvg) {
            e.preventDefault();
            selected.dispose(true, true);
            return;
          }
        }
      }

      if (!meta) return;

      switch (e.key) {
        case "Enter":
          if (isTypingInBlockly()) return;
          e.preventDefault();
          onRun();
          break;

        case "s":
        case "S":
          if (isTypingInBlockly()) return;
          e.preventDefault();
          onDownload();
          break;

        case "z":
        case "Z":
          if (!isTypingInBlockly()) {
            e.preventDefault();
            if (e.shiftKey) {
              onRedo();
            } else {
              onUndo();
            }
          }
          break;

        case "y":
        case "Y":
          if (!isTypingInBlockly()) {
            e.preventDefault();
            onRedo();
          }
          break;
      }
    };

    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [
    onRun,
    onDownload,
    onUndo,
    onRedo,
    workspace,
    disabled,
    multiSelectedIds,
    onClearMultiSelect,
  ]);
}
