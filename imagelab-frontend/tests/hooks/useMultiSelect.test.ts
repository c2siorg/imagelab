/**
 * @vitest-environment jsdom
 */
import { describe, it, expect, vi, afterEach } from "vitest";
import { act, cleanup, renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useMultiSelect } from "../../src/hooks/useMultiSelect";

type ChangeListener = (event: Blockly.Events.Abstract) => void;

const SVG_NS = "http://www.w3.org/2000/svg";

// A fake workspace: real SVG elements for the outline class, and a captured change
// listener so Blockly events can be sent to the hook directly.
function createFakeWorkspace(ids: string[]) {
  const svg = document.createElementNS(SVG_NS, "svg");
  const blocks = ids.map((id) => {
    const root = document.createElementNS(SVG_NS, "g");
    return { id, getSvgRoot: () => root };
  });
  let listener: ChangeListener | null = null;
  const fake = {
    rendered: true,
    getParentSvg: () => svg,
    getAllBlocks: () => blocks,
    addChangeListener: vi.fn((fn: ChangeListener) => {
      listener = fn;
      return fn;
    }),
    removeChangeListener: vi.fn(),
  };

  const emit = (event: Record<string, unknown>) => {
    if (!listener) throw new Error("useMultiSelect did not register a change listener");
    listener(event as unknown as Blockly.Events.Abstract);
  };

  // Blockly reports the click after the pointerdown, so send both in that order
  const click = (blockId: string | null, keys: MouseEventInit = {}) => {
    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", keys));
      emit({ type: Blockly.Events.CLICK, blockId });
    });
  };

  const outlined = () =>
    blocks
      .filter((b) => b.getSvgRoot().classList.contains("imagelab-multi-selected"))
      .map((b) => b.id);

  return { fake, workspace: fake as unknown as Blockly.WorkspaceSvg, emit, click, outlined };
}

afterEach(cleanup);

describe("useMultiSelect", () => {
  it("adds and removes blocks with Shift, Ctrl or Cmd-click", () => {
    const ws = createFakeWorkspace(["a", "b", "c"]);
    const { result } = renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    ws.click("b", { shiftKey: true });
    expect(result.current).toEqual(["a", "b"]);

    ws.click("a", { ctrlKey: true });
    expect(result.current).toEqual(["b"]);
  });

  it("outlines only the selected blocks", () => {
    const ws = createFakeWorkspace(["a", "b", "c"]);
    renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    ws.click("c", { metaKey: true });
    expect(ws.outlined()).toEqual(["a", "c"]);

    ws.click("a", { metaKey: true });
    expect(ws.outlined()).toEqual(["c"]);
  });

  it("clears the selection on a plain click", () => {
    const ws = createFakeWorkspace(["a", "b"]);
    const { result } = renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    ws.click("b");
    expect(result.current).toEqual([]);
  });

  it("clears the selection on a click on empty canvas", () => {
    const ws = createFakeWorkspace(["a"]);
    const { result } = renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    ws.click(null);
    expect(result.current).toEqual([]);
  });

  it("clears the selection on Escape", () => {
    const ws = createFakeWorkspace(["a"]);
    const { result } = renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });
    expect(result.current).toEqual([]);
  });

  it("drops deleted blocks from the selection", () => {
    const ws = createFakeWorkspace(["a", "b"]);
    const { result } = renderHook(() => useMultiSelect(ws.workspace, true));

    ws.click("a", { metaKey: true });
    ws.click("b", { metaKey: true });
    act(() => ws.emit({ type: Blockly.Events.BLOCK_DELETE, ids: ["a"] }));
    expect(result.current).toEqual(["b"]);
  });

  it("clears the selection when turned off, e.g. by the range picker", () => {
    const ws = createFakeWorkspace(["a"]);
    const { result, rerender } = renderHook(
      ({ enabled }) => useMultiSelect(ws.workspace, enabled),
      { initialProps: { enabled: true } },
    );

    ws.click("a", { metaKey: true });
    expect(result.current).toEqual(["a"]);

    rerender({ enabled: false });
    expect(result.current).toEqual([]);
    expect(ws.outlined()).toEqual([]);
  });

  it("does not listen for clicks while turned off", () => {
    const ws = createFakeWorkspace(["a"]);
    renderHook(() => useMultiSelect(ws.workspace, false));
    expect(ws.fake.addChangeListener).not.toHaveBeenCalled();
  });
});
