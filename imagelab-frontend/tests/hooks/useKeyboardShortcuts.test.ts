/**
 * @vitest-environment jsdom
 */
import { describe, it, expect, vi, afterEach } from "vitest";
import { cleanup, renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useKeyboardShortcuts } from "../../src/hooks/useKeyboardShortcuts";

// The block Blockly itself has selected (yellow outline); null means none
const selection = vi.hoisted(() => ({ block: null as unknown }));

vi.mock("blockly", async (importOriginal) => {
  const actual = await importOriginal<typeof import("blockly")>();
  return { ...actual, common: { ...actual.common, getSelected: () => selection.block } };
});

function setup(
  multiSelectedIds: string[],
  selectedId?: string,
  { readOnly = false, dragging = false, undeletable = [] as string[] } = {},
) {
  const blocks = new Map(
    ["a", "b", "c"].map((id) => [
      id,
      { id, dispose: vi.fn(), isDeletable: () => !undeletable.includes(id) },
    ]),
  );
  const workspace = {
    getBlockById: vi.fn((id: string) => blocks.get(id) ?? null),
    isReadOnly: () => readOnly,
    isDragging: () => dragging,
  } as unknown as Blockly.WorkspaceSvg;
  if (selectedId) {
    // A real BlockSvg prototype so the `instanceof Blockly.BlockSvg` check passes
    selection.block = Object.assign(
      Object.create(Blockly.BlockSvg.prototype),
      blocks.get(selectedId),
    );
  }

  renderHook(() =>
    useKeyboardShortcuts({
      onRun: vi.fn(),
      onDownload: vi.fn(),
      onUndo: vi.fn(),
      onRedo: vi.fn(),
      workspace,
      multiSelectedIds,
    }),
  );
  return (id: string) => blocks.get(id)?.dispose;
}

afterEach(() => {
  cleanup();
  selection.block = null;
});

describe("useKeyboardShortcuts multi-select delete", () => {
  it.each(["Delete", "Backspace"])("%s disposes every multi-selected block", (key) => {
    const disposeOf = setup(["a", "c"]);
    window.dispatchEvent(new KeyboardEvent("keydown", { key }));

    expect(disposeOf("a")).toHaveBeenCalledWith(true, true);
    expect(disposeOf("c")).toHaveBeenCalledWith(true, true);
    expect(disposeOf("b")).not.toHaveBeenCalled();
  });

  it("skips selected ids whose block no longer exists", () => {
    const disposeOf = setup(["a", "gone"]);
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));

    expect(disposeOf("a")).toHaveBeenCalledWith(true, true);
  });

  it("deletes only the multi-selected blocks, not another block Blockly has selected", () => {
    // e.g. a block that was toggled off with a modifier-click is still Blockly's selection
    const disposeOf = setup(["a"], "c");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));

    expect(disposeOf("a")).toHaveBeenCalledWith(true, true);
    expect(disposeOf("c")).not.toHaveBeenCalled();
    expect(disposeOf("b")).not.toHaveBeenCalled();
  });

  it("disposes the Blockly-selected block once when it is also multi-selected", () => {
    const disposeOf = setup(["a", "c"], "c");
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));

    expect(disposeOf("c")).toHaveBeenCalledTimes(1);
  });

  it("deletes nothing in a read-only workspace or during a drag", () => {
    const readOnly = setup(["a"], "b", { readOnly: true });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));
    cleanup();
    const dragging = setup(["a"], "b", { dragging: true });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));

    for (const disposeOf of [readOnly, dragging]) {
      expect(disposeOf("a")).not.toHaveBeenCalled();
      expect(disposeOf("b")).not.toHaveBeenCalled();
    }
  });

  it("skips blocks that cannot be deleted", () => {
    const disposeOf = setup(["a", "b"], undefined, { undeletable: ["b"] });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete" }));

    expect(disposeOf("a")).toHaveBeenCalledWith(true, true);
    expect(disposeOf("b")).not.toHaveBeenCalled();
  });
});
