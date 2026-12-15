/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import * as Blockly from "blockly";
import { useMultiSelect } from "../../src/hooks/useMultiSelect";

type Listener = (event: Blockly.Events.Abstract) => void;

interface MockBlock {
  id: string;
  x: number;
  y: number;
  width: number;
  height: number;
  parent: MockBlock | null;
  children: MockBlock[];
  svgRoot: SVGGElement;
  getSvgRoot: () => SVGGElement;
  getRelativeToSurfaceXY: () => Blockly.utils.Coordinate;
  getBoundingRectangleWithoutChildren: () => Blockly.utils.Rect;
  getDescendants: () => MockBlock[];
  getParent: () => MockBlock | null;
  isDeadOrDying: () => boolean;
  isMovable: () => boolean;
  isInsertionMarker: () => boolean;
  isInFlyout: boolean;
  unplug: () => void;
  moveBy: (dx: number, dy: number) => void;
}

function makeMockBlock(id: string, x: number, y: number, width = 80, height = 40): MockBlock {
  const svgRoot = document.createElementNS("http://www.w3.org/2000/svg", "g");
  const block: MockBlock = {
    id,
    x,
    y,
    width,
    height,
    parent: null,
    children: [],
    svgRoot,
    getSvgRoot: () => svgRoot,
    getRelativeToSurfaceXY: () => new Blockly.utils.Coordinate(block.x, block.y),
    getBoundingRectangleWithoutChildren: () =>
      new Blockly.utils.Rect(block.y, block.y + block.height, block.x, block.x + block.width),
    getDescendants: () => [block, ...block.children.flatMap((c) => c.getDescendants())],
    getParent: () => block.parent,
    isDeadOrDying: () => false,
    isMovable: () => true,
    isInsertionMarker: () => false,
    isInFlyout: false,
    unplug: () => {
      block.parent = null;
    },
    moveBy: (dx: number, dy: number) => {
      block.x += dx;
      block.y += dy;
      for (const child of block.children) {
        child.moveBy(dx, dy);
      }
    },
  };
  return block;
}

function createHarness() {
  const injectionDiv = document.createElement("div");
  injectionDiv.getBoundingClientRect = () =>
    ({ left: 0, top: 0, width: 800, height: 600, right: 800, bottom: 600 }) as DOMRect;

  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const background = document.createElementNS("http://www.w3.org/2000/svg", "rect");
  background.setAttribute("class", "blocklyMainBackground");
  svg.appendChild(background);
  injectionDiv.appendChild(svg);
  document.body.appendChild(injectionDiv);

  const blocks: MockBlock[] = [
    makeMockBlock("b1", 20, 20),
    makeMockBlock("b2", 140, 20),
    makeMockBlock("b3", 400, 300),
  ];
  const listeners = new Set<Listener>();

  const workspace = {
    rendered: true,
    scale: 1,
    getParentSvg: () => svg,
    getInjectionDiv: () => injectionDiv,
    getOriginOffsetInPixels: () => new Blockly.utils.Coordinate(0, 0),
    getAllBlocks: () => [...blocks],
    getBlockById: (id: string) => blocks.find((b) => b.id === id) ?? null,
    addChangeListener: (fn: Listener) => {
      listeners.add(fn);
      return fn;
    },
    removeChangeListener: (fn: Listener) => {
      listeners.delete(fn);
    },
  } as unknown as Blockly.WorkspaceSvg;

  const emit = (event: Partial<Blockly.Events.Abstract> & Record<string, unknown>) => {
    for (const fn of listeners) {
      fn(event as unknown as Blockly.Events.Abstract);
    }
  };

  return { workspace, injectionDiv, svg, background, blocks, emit };
}

describe("useMultiSelect", () => {
  beforeEach(() => {
    vi.spyOn(Blockly.utils.svgMath, "screenToWsCoordinates").mockImplementation(
      (_ws, coord) => new Blockly.utils.Coordinate(coord.x, coord.y),
    );
  });

  afterEach(() => {
    document.body.innerHTML = "";
    vi.restoreAllMocks();
  });

  it("toggles blocks on Shift-click and Ctrl/Cmd-click and clears on Escape or canvas click", () => {
    const { workspace, svg, background, blocks, emit } = createHarness();
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
    });
    expect(result.current.selectedIds).toEqual(["b1"]);
    expect(blocks[0].svgRoot.classList.contains("imagelab-multi-selected")).toBe(true);

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, ctrlKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b2" });
    });
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);
    expect(blocks[1].svgRoot.classList.contains("imagelab-multi-selected")).toBe(true);

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, metaKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
    });
    expect(result.current.selectedIds).toEqual(["b2"]);
    expect(blocks[0].svgRoot.classList.contains("imagelab-multi-selected")).toBe(false);

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });
    expect(result.current.selectedIds).toEqual([]);

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
    });
    expect(result.current.selectedIds).toEqual(["b1"]);

    act(() => {
      background.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, button: 0, clientX: 5, clientY: 5 }),
      );
      window.dispatchEvent(new MouseEvent("pointerup", { clientX: 5, clientY: 5 }));
    });
    expect(result.current.selectedIds).toEqual([]);
  });

  it("draws a marquee box on empty-canvas drag and selects intersecting blocks", () => {
    const { workspace, injectionDiv, background } = createHarness();
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      background.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, button: 0, clientX: 10, clientY: 10 }),
      );
      window.dispatchEvent(new MouseEvent("pointermove", { clientX: 160, clientY: 70 }));
    });

    const marquee = injectionDiv.querySelector('[data-testid="workspace-marquee-box"]');
    expect(marquee).not.toBeNull();
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);

    act(() => {
      window.dispatchEvent(new MouseEvent("pointerup", { clientX: 160, clientY: 70 }));
    });

    expect(injectionDiv.querySelector('[data-testid="workspace-marquee-box"]')).toBeNull();
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);
  });

  it("does not intercept empty-canvas drag when Space is held for panning", () => {
    const { workspace, injectionDiv, background, svg } = createHarness();
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));
    const parentSpy = vi.fn();
    injectionDiv.addEventListener("pointerdown", parentSpy);

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { code: "Space" }));
      background.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, button: 0, clientX: 10, clientY: 10 }),
      );
      window.dispatchEvent(new MouseEvent("pointermove", { clientX: 160, clientY: 70 }));
    });

    expect(parentSpy).toHaveBeenCalled();
    expect(injectionDiv.querySelector('[data-testid="workspace-marquee-box"]')).toBeNull();
    expect(result.current.selectedIds).toEqual([]);

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keyup", { code: "Space" }));
      window.dispatchEvent(new MouseEvent("pointerup", { clientX: 160, clientY: 70 }));
    });
    expect(svg).toBeDefined();
  });

  it("moves all selected blocks preserving relative offsets when dragging one selected block", () => {
    const { workspace, svg, blocks, emit } = createHarness();
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b2" });
    });
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);

    act(() => {
      emit({ type: Blockly.Events.BLOCK_DRAG, blockId: "b1", isStart: true });
      blocks[0].x += 50;
      blocks[0].y += 30;
      emit({ type: Blockly.Events.BLOCK_DRAG, blockId: "b1", isStart: false });
      emit({
        type: Blockly.Events.BLOCK_MOVE,
        blockId: "b1",
        reason: ["drag"],
        group: "drag-group-1",
      });
    });

    expect(blocks[0].x).toBe(70);
    expect(blocks[0].y).toBe(50);
    expect(blocks[1].x).toBe(190);
    expect(blocks[1].y).toBe(50);
    expect(blocks[2].x).toBe(400);
    expect(blocks[2].y).toBe(300);
  });

  it("prunes deleted blocks and disables/clears when enabled becomes false", () => {
    const { workspace, svg, emit } = createHarness();
    const { result, rerender } = renderHook(
      ({ enabled }) => useMultiSelect(workspace, { enabled }),
      { initialProps: { enabled: true } },
    );

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b2" });
    });
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);

    act(() => {
      emit({ type: Blockly.Events.BLOCK_DELETE, ids: ["b1"] });
    });
    expect(result.current.selectedIds).toEqual(["b2"]);

    rerender({ enabled: false });
    expect(result.current.selectedIds).toEqual([]);
  });
});
