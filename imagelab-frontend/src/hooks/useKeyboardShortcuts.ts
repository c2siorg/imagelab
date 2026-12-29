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
}: ShortcutHandlers) {
  useEffect(() => {
    if (disabled) return;

    const handler = (e: KeyboardEvent) => {
      const meta = e.ctrlKey || e.metaKey;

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

    // Delete/Backspace runs in the capture phase, before Blockly's own Delete shortcut on the
    // workspace, and stops the event when it deletes, so blocks are deleted only here and once
    const deleteHandler = (e: KeyboardEvent) => {
      if ((e.key !== "Delete" && e.key !== "Backspace") || !workspace || isTypingInBlockly())
        return;
      // Nothing is deleted in a read-only workspace or during a drag (Blockly's own guards)
      if (workspace.isReadOnly() || workspace.isDragging()) return;
      // With a multi-selection, delete exactly the outlined blocks, as one undo step
      let targets = multiSelectedIds
        .map((id) => workspace.getBlockById(id))
        .filter((block): block is Blockly.BlockSvg => block !== null);
      if (targets.length === 0) {
        const selected = Blockly.common.getSelected();
        if (selected instanceof Blockly.BlockSvg) targets = [selected];
      }
      if (targets.length === 0) return;
      e.preventDefault();
      e.stopPropagation();
      const blocks = targets.filter((block) => block.isDeletable());
      if (blocks.length === 0) return;
      Blockly.Events.setGroup(true);
      for (const block of blocks) block.dispose(true, true);
      Blockly.Events.setGroup(false);
    };

    window.addEventListener("keydown", deleteHandler, true);
    window.addEventListener("keydown", handler);
    return () => {
      window.removeEventListener("keydown", deleteHandler, true);
      window.removeEventListener("keydown", handler);
    };
  }, [onRun, onDownload, onUndo, onRedo, workspace, disabled, multiSelectedIds]);
}
