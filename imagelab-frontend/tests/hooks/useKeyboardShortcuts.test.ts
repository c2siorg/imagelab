/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useKeyboardShortcuts } from "../../src/hooks/useKeyboardShortcuts";

describe("useKeyboardShortcuts batch deletion", () => {
  const noop = () => {};

  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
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
});
