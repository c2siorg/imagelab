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
  // Blockly uses <input> and <textarea> for field editors; ignore <select> too.
  if (tag === "input" || tag === "textarea" || tag === "select") return true;
  // contenteditable divs used by some Blockly fields
  if ((active as HTMLElement).isContentEditable) return true;
  return false;
}

function isModalOpen(): boolean {
  return document.querySelector('[role="dialog"], [role="alertdialog"]') !== null;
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
      if (isModalOpen()) return;
      const meta = e.ctrlKey || e.metaKey;
      const isReadOnly = Boolean(workspace?.isReadOnly?.());

      // Delete/Backspace: remove multi-selected blocks, or the single selected Blockly block (not when typing)
      if ((e.key === "Delete" || e.key === "Backspace") && !isTypingInBlockly()) {
        if (!workspace || isReadOnly) return;
        if (multiSelectedIds.length > 0) {
          e.preventDefault();
          // Stop Blockly's injection-div shortcut handler from also deleting a focused-but-deselected block.
          e.stopPropagation();
          const prevGroup = Blockly.Events.getGroup();
          Blockly.Events.setGroup(true);
          try {
            for (const id of multiSelectedIds) {
              const block = workspace.getBlockById(id);
              if (block && !block.isDeadOrDying?.() && (block.isDeletable?.() ?? true)) {
                block.dispose(true, true);
              }
            }
          } finally {
            Blockly.Events.setGroup(prevGroup);
          }
          onClearMultiSelect?.();
          return;
        }

        const selected = Blockly.common.getSelected();
        if (
          selected &&
          selected instanceof Blockly.BlockSvg &&
          (selected.isDeletable?.() ?? true)
        ) {
          e.preventDefault();
          selected.dispose(true, true);
          return;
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
          if (!isReadOnly && !isTypingInBlockly()) {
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
          if (!isReadOnly && !isTypingInBlockly()) {
            e.preventDefault();
            onRedo();
          }
          break;
      }
    };

    // Capture phase ensures batch Delete runs before Blockly's own keydown handler.
    window.addEventListener("keydown", handler, true);
    return () => window.removeEventListener("keydown", handler, true);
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
