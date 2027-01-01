/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useKeyboardShortcuts } from "../../src/hooks/useKeyboardShortcuts";

describe("useKeyboardShortcuts batch deletion", () => {
  const noop = () => {};

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    cleanup();
    document.body.innerHTML = "";
    vi.restoreAllMocks();
  });

  it("disposes every multi-selected block in one undo group on Delete and Backspace", () => {
    const blockA = { id: "a", isDeadOrDying: () => false, dispose: vi.fn() };
    const blockB = { id: "b", isDeadOrDying: () => false, dispose: vi.fn() };
    const workspace = {
      getBlockById: vi.fn((id: string) => (id === "a" ? blockA : id === "b" ? blockB : null)),
    } as unknown as Blockly.WorkspaceSvg;

    const setGroupSpy = vi.spyOn(Blockly.Events, "setGroup");
    const onClearMultiSelect = vi.fn();

    renderHook(() =>
      useKeyboardShortcuts({
        onRun: noop,
        onDownload: noop,
        onUndo: noop,
        onRedo: noop,
        workspace,
        multiSelectedIds: ["a", "b"],
        onClearMultiSelect,
      }),
    );

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));

    expect(blockA.dispose).toHaveBeenCalledWith(true, true);
    expect(blockB.dispose).toHaveBeenCalledWith(true, true);
    expect(onClearMultiSelect).toHaveBeenCalledTimes(1);
    expect(setGroupSpy).toHaveBeenCalledWith(true);

    blockA.dispose.mockClear();
    blockB.dispose.mockClear();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", cancelable: true }));
    expect(blockA.dispose).toHaveBeenCalledWith(true, true);
    expect(blockB.dispose).toHaveBeenCalledWith(true, true);
  });

  it("ignores Delete when typing in an input field", () => {
    const blockA = { id: "a", isDeadOrDying: () => false, dispose: vi.fn() };
    const workspace = {
      getBlockById: vi.fn(() => blockA),
    } as unknown as Blockly.WorkspaceSvg;

    const input = document.createElement("input");
    document.body.appendChild(input);
    input.focus();

    renderHook(() =>
      useKeyboardShortcuts({
        onRun: noop,
        onDownload: noop,
        onUndo: noop,
        onRedo: noop,
        workspace,
        multiSelectedIds: ["a"],
      }),
    );

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    expect(blockA.dispose).not.toHaveBeenCalled();
  });

  it("does not dispose a focused block that is not in multiSelectedIds during batch delete", () => {
    const selectedBlock = { id: "a", isDeadOrDying: () => false, dispose: vi.fn() };
    const deselectedFocused = Object.assign(Object.create(Blockly.BlockSvg.prototype), {
      id: "b",
      isDeadOrDying: () => false,
      dispose: vi.fn(),
    });
    const workspace = {
      getBlockById: vi.fn((id: string) =>
        id === "a" ? selectedBlock : id === "b" ? deselectedFocused : null,
      ),
    } as unknown as Blockly.WorkspaceSvg;

    vi.spyOn(Blockly.common, "getSelected").mockReturnValue(
      deselectedFocused as unknown as Blockly.ICopyable<Blockly.ICopyData>,
    );

    renderHook(() =>
      useKeyboardShortcuts({
        onRun: noop,
        onDownload: noop,
        onUndo: noop,
        onRedo: noop,
        workspace,
        multiSelectedIds: ["a"],
      }),
    );

    // Simulate Blockly's injection-div bubble keydown handler deleting the focused block if not stopped.
    const injectionDiv = document.createElement("div");
    document.body.appendChild(injectionDiv);
    const blocklyHandler = vi.fn(() => deselectedFocused.dispose(true, true));
    injectionDiv.addEventListener("keydown", blocklyHandler);

    injectionDiv.dispatchEvent(
      new KeyboardEvent("keydown", { key: "Backspace", bubbles: true, cancelable: true }),
    );
    expect(selectedBlock.dispose).toHaveBeenCalledWith(true, true);
    expect(blocklyHandler).not.toHaveBeenCalled();
    expect(deselectedFocused.dispose).not.toHaveBeenCalled();
  });

  it("does not delete blocks or run undo/redo on a read-only workspace", () => {
    const singleBlock = Object.assign(Object.create(Blockly.BlockSvg.prototype), {
      id: "s",
      isDeadOrDying: () => false,
      isDeletable: () => true,
      dispose: vi.fn(),
    });
    const multiBlock = {
      id: "m",
      isDeadOrDying: () => false,
      isDeletable: () => true,
      dispose: vi.fn(),
    };
    const workspace = {
      isReadOnly: () => true,
      getBlockById: vi.fn((id: string) => (id === "m" ? multiBlock : null)),
    } as unknown as Blockly.WorkspaceSvg;

    vi.spyOn(Blockly.common, "getSelected").mockReturnValue(
      singleBlock as unknown as Blockly.ICopyable<Blockly.ICopyData>,
    );
    const onUndo = vi.fn();
    const onRedo = vi.fn();
    const onRun = vi.fn();
    const onDownload = vi.fn();

    const { rerender } = renderHook(
      ({ ids }: { ids: string[] }) =>
        useKeyboardShortcuts({
          onRun,
          onDownload,
          onUndo,
          onRedo,
          workspace,
          multiSelectedIds: ids,
        }),
      { initialProps: { ids: ["m"] } },
    );

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    expect(multiBlock.dispose).not.toHaveBeenCalled();

    rerender({ ids: [] });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", cancelable: true }));
    expect(singleBlock.dispose).not.toHaveBeenCalled();

    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "z", ctrlKey: true, cancelable: true }),
    );
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "z", ctrlKey: true, shiftKey: true, cancelable: true }),
    );
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "y", ctrlKey: true, cancelable: true }),
    );
    expect(onUndo).not.toHaveBeenCalled();
    expect(onRedo).not.toHaveBeenCalled();

    // Shared-link viewers can still run and download.
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, cancelable: true }),
    );
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "s", ctrlKey: true, cancelable: true }),
    );
    expect(onRun).toHaveBeenCalledTimes(1);
    expect(onDownload).toHaveBeenCalledTimes(1);
  });

  it("skips non-deletable blocks on Delete and Backspace", () => {
    const lockedSingle = Object.assign(Object.create(Blockly.BlockSvg.prototype), {
      id: "locked-s",
      isDeadOrDying: () => false,
      isDeletable: () => false,
      dispose: vi.fn(),
    });
    const lockedMulti = {
      id: "locked-m",
      isDeadOrDying: () => false,
      isDeletable: () => false,
      dispose: vi.fn(),
    };
    const deletableMulti = {
      id: "open-m",
      isDeadOrDying: () => false,
      isDeletable: () => true,
      dispose: vi.fn(),
    };
    const workspace = {
      isReadOnly: () => false,
      getBlockById: vi.fn((id: string) =>
        id === "locked-m" ? lockedMulti : id === "open-m" ? deletableMulti : null,
      ),
    } as unknown as Blockly.WorkspaceSvg;

    vi.spyOn(Blockly.common, "getSelected").mockReturnValue(
      lockedSingle as unknown as Blockly.ICopyable<Blockly.ICopyData>,
    );

    const { rerender } = renderHook(
      ({ ids }: { ids: string[] }) =>
        useKeyboardShortcuts({
          onRun: noop,
          onDownload: noop,
          onUndo: noop,
          onRedo: noop,
          workspace,
          multiSelectedIds: ids,
        }),
      { initialProps: { ids: ["locked-m", "open-m"] } },
    );

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    expect(lockedMulti.dispose).not.toHaveBeenCalled();
    expect(deletableMulti.dispose).toHaveBeenCalledWith(true, true);

    rerender({ ids: [] });
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    expect(lockedSingle.dispose).not.toHaveBeenCalled();
  });

  it.each(["dialog", "alertdialog"])(
    "ignores workspace shortcuts while a role=%s modal is open",
    (role) => {
      const dialog = document.createElement("div");
      dialog.setAttribute("role", role);
      const button = document.createElement("button");
      dialog.appendChild(button);
      document.body.appendChild(dialog);
      button.focus();

      const block = Object.assign(Object.create(Blockly.BlockSvg.prototype), {
        id: "b",
        isDeadOrDying: () => false,
        isDeletable: () => true,
        dispose: vi.fn(),
      });
      const workspace = {
        isReadOnly: () => false,
        getBlockById: vi.fn(() => block),
      } as unknown as Blockly.WorkspaceSvg;
      vi.spyOn(Blockly.common, "getSelected").mockReturnValue(
        block as unknown as Blockly.ICopyable<Blockly.ICopyData>,
      );
      const onRun = vi.fn();
      const onDownload = vi.fn();
      const onUndo = vi.fn();
      const onRedo = vi.fn();

      renderHook(() =>
        useKeyboardShortcuts({
          onRun,
          onDownload,
          onUndo,
          onRedo,
          workspace,
        }),
      );

      button.dispatchEvent(
        new KeyboardEvent("keydown", { key: "Delete", bubbles: true, cancelable: true }),
      );
      button.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "Enter",
          ctrlKey: true,
          bubbles: true,
          cancelable: true,
        }),
      );
      button.dispatchEvent(
        new KeyboardEvent("keydown", { key: "s", ctrlKey: true, bubbles: true, cancelable: true }),
      );
      button.dispatchEvent(
        new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true, cancelable: true }),
      );
      button.dispatchEvent(
        new KeyboardEvent("keydown", { key: "y", ctrlKey: true, bubbles: true, cancelable: true }),
      );

      expect(block.dispose).not.toHaveBeenCalled();
      expect(onRun).not.toHaveBeenCalled();
      expect(onDownload).not.toHaveBeenCalled();
      expect(onUndo).not.toHaveBeenCalled();
      expect(onRedo).not.toHaveBeenCalled();
    },
  );

  it("ignores shortcuts when focus is inside a select element", () => {
    const select = document.createElement("select");
    document.body.appendChild(select);
    select.focus();

    const block = {
      id: "a",
      isDeadOrDying: () => false,
      isDeletable: () => true,
      dispose: vi.fn(),
    };
    const workspace = {
      isReadOnly: () => false,
      getBlockById: vi.fn(() => block),
    } as unknown as Blockly.WorkspaceSvg;
    const onRun = vi.fn();

    renderHook(() =>
      useKeyboardShortcuts({
        onRun,
        onDownload: noop,
        onUndo: noop,
        onRedo: noop,
        workspace,
        multiSelectedIds: ["a"],
      }),
    );

    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", cancelable: true }));
    window.dispatchEvent(
      new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, cancelable: true }),
    );
    expect(block.dispose).not.toHaveBeenCalled();
    expect(onRun).not.toHaveBeenCalled();
  });
});
