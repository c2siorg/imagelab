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

  it("leaves one-finger touch drags on empty canvas to Blockly panning", () => {
    const { workspace, injectionDiv, svg, background } = createHarness();
    const parentSpy = vi.fn();
    injectionDiv.addEventListener("pointerdown", parentSpy);
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      const touchEvent = new MouseEvent("pointerdown", {
        bubbles: true,
        button: 0,
        clientX: 10,
        clientY: 10,
      });
      Object.defineProperty(touchEvent, "pointerType", { value: "touch" });
      background.dispatchEvent(touchEvent);
      window.dispatchEvent(new MouseEvent("pointermove", { clientX: 160, clientY: 70 }));
    });

    expect(parentSpy).toHaveBeenCalled();
    expect(injectionDiv.querySelector('[data-testid="workspace-marquee-box"]')).toBeNull();
    expect(result.current.selectedIds).toEqual([]);

    act(() => {
      window.dispatchEvent(new MouseEvent("pointerup", { clientX: 160, clientY: 70 }));
    });
    expect(svg).toBeDefined();
  });

  it("moves selected peers with exact relative offsets during real Blockly drags (root and parented child)", async () => {
    const prevRAF = window.requestAnimationFrame;
    const prevCAF = window.cancelAnimationFrame;
    const prevBBox = (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox;
    const prevTextLen = (
      SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
    ).getComputedTextLength;
    const prevGetContext = HTMLCanvasElement.prototype.getContext;
    const prevBeginElement = (SVGElement.prototype as SVGElement & { beginElement?: () => void })
      .beginElement;

    window.requestAnimationFrame = (cb) => window.setTimeout(() => cb(0), 0);
    window.cancelAnimationFrame = (id) => window.clearTimeout(id);
    (SVGElement.prototype as SVGElement & { beginElement?: () => void }).beginElement = () => {};
    (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox = () =>
      ({ x: 0, y: 0, width: 100, height: 40 }) as DOMRect;
    (
      SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
    ).getComputedTextLength = () => 50;
    HTMLCanvasElement.prototype.getContext = (() => ({
      font: "",
      measureText: (text: string) => ({ width: text.length * 7 }),
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;

    if (!Blockly.Blocks["t_multiselect_stmt"]) {
      Blockly.defineBlocksWithJsonArray([
        {
          type: "t_multiselect_stmt",
          message0: "step",
          previousStatement: null,
          nextStatement: null,
        },
      ]);
    }

    const container = document.createElement("div");
    document.body.appendChild(container);
    const realWs = Blockly.inject(container, {
      move: { drag: true },
      renderer: "zelos",
      grid: { spacing: 20, length: 3, colour: "#ccc", snap: true },
      // Disable Blockly's default remote sound fetches (blockly-demo.appspot.com).
      sounds: false,
    });
    // Give jsdom a realistic 800x600 viewport so in-bounds clamping doesn't pull dragged blocks to (0, 0).
    vi.spyOn(realWs.getMetricsManager(), "getViewMetrics").mockReturnValue({
      left: 0,
      top: 0,
      width: 800,
      height: 600,
    });

    const flush = () => new Promise((resolve) => setTimeout(resolve, 40));

    try {
      const b1 = realWs.newBlock("t_multiselect_stmt", "b1");
      b1.initSvg();
      b1.render();
      b1.moveBy(20, 20);

      const b2 = realWs.newBlock("t_multiselect_stmt", "b2");
      b2.initSvg();
      b2.render();
      b2.moveBy(200, 100);

      const parent = realWs.newBlock("t_multiselect_stmt", "parent");
      parent.initSvg();
      parent.render();
      parent.moveBy(20, 140);

      const child = realWs.newBlock("t_multiselect_stmt", "child");
      child.initSvg();
      child.render();
      parent.nextConnection!.connect(child.previousConnection!);

      await flush();

      const { result, unmount } = renderHook(() => useMultiSelect(realWs, { enabled: true }));
      const svg = realWs.getParentSvg();

      // Case 1: Dragging a root block preserves exact offset even though drag-start fires after initial movement.
      act(() => {
        svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      });
      await act(async () => {
        Blockly.Events.fire(new Blockly.Events.Click(b1, null, Blockly.Events.ClickTarget.BLOCK));
        svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
        Blockly.Events.fire(new Blockly.Events.Click(b2, null, Blockly.Events.ClickTarget.BLOCK));
        await flush();
      });
      expect(result.current.selectedIds).toEqual(["b1", "b2"]);

      const b1Start = b1.getRelativeToSurfaceXY().clone();
      const b2Start = b2.getRelativeToSurfaceXY().clone();

      // Use real Blockly Dragger at zoom 1.44 with grid snap enabled so 'drag' + 'snap' both fire.
      realWs.setScale(1.44);
      await act(async () => {
        const dragger = new Blockly.dragging.Dragger(b1, realWs);
        dragger.onDragStart({ clientX: 0, clientY: 0, shiftKey: false, button: 0 } as PointerEvent);
        dragger.onDrag(
          { clientX: 120, clientY: 40 } as PointerEvent,
          new Blockly.utils.Coordinate(120, 40),
        );
        dragger.onDragEnd({ clientX: 120, clientY: 40 } as PointerEvent);
        await flush();
      });

      const b1After = b1.getRelativeToSurfaceXY();
      const b2After = b2.getRelativeToSurfaceXY();
      expect(b2After.x - b2Start.x).toBeCloseTo(b1After.x - b1Start.x, 5);
      expect(b2After.y - b2Start.y).toBeCloseTo(b1After.y - b1Start.y, 5);

      // Verify a single undo reverts both dragged block and peer, and redo reapplies both.
      await act(async () => {
        realWs.undo(false);
        await flush();
      });
      expect(b1.getRelativeToSurfaceXY().x).toBeCloseTo(b1Start.x, 5);
      expect(b1.getRelativeToSurfaceXY().y).toBeCloseTo(b1Start.y, 5);
      expect(b2.getRelativeToSurfaceXY().x).toBeCloseTo(b2Start.x, 5);
      expect(b2.getRelativeToSurfaceXY().y).toBeCloseTo(b2Start.y, 5);

      await act(async () => {
        realWs.undo(true);
        await flush();
      });
      expect(b1.getRelativeToSurfaceXY().x).toBeCloseTo(b1After.x, 5);
      expect(b1.getRelativeToSurfaceXY().y).toBeCloseTo(b1After.y, 5);
      expect(b2.getRelativeToSurfaceXY().x).toBeCloseTo(b2After.x, 5);
      expect(b2.getRelativeToSurfaceXY().y).toBeCloseTo(b2After.y, 5);

      // Case 2: Dragging a parented child emits 'disconnect', 'drag', and 'snap';
      // peer must match total delta AND undo/redo must move both together.
      realWs.setScale(1);
      await act(async () => {
        svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
        window.dispatchEvent(new MouseEvent("pointerup"));
        Blockly.Events.fire(new Blockly.Events.Click(b1, null, Blockly.Events.ClickTarget.BLOCK));
        svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
        window.dispatchEvent(new MouseEvent("pointerup"));
        Blockly.Events.fire(
          new Blockly.Events.Click(child, null, Blockly.Events.ClickTarget.BLOCK),
        );
        await flush();
      });
      expect(result.current.selectedIds).toEqual(["b2", "child"]);

      const childStart = child.getRelativeToSurfaceXY().clone();
      const peerStart = b2.getRelativeToSurfaceXY().clone();

      await act(async () => {
        const dragger = new Blockly.dragging.Dragger(child, realWs);
        dragger.onDragStart({ clientX: 0, clientY: 0, shiftKey: false, button: 0 } as PointerEvent);
        dragger.onDrag(
          { clientX: 150, clientY: -50 } as PointerEvent,
          new Blockly.utils.Coordinate(150, -50),
        );
        dragger.onDragEnd({ clientX: 150, clientY: -50 } as PointerEvent);
        await flush();
      });

      const childAfter = child.getRelativeToSurfaceXY();
      const peerAfter = b2.getRelativeToSurfaceXY();
      expect(child.getParent()).toBeNull();
      expect(peerAfter.x - peerStart.x).toBeCloseTo(childAfter.x - childStart.x, 5);
      expect(peerAfter.y - peerStart.y).toBeCloseTo(childAfter.y - childStart.y, 5);

      await act(async () => {
        realWs.undo(false);
        await flush();
      });
      expect(child.getParent()?.id).toBe("parent");
      expect(b2.getRelativeToSurfaceXY().x).toBeCloseTo(peerStart.x, 5);
      expect(b2.getRelativeToSurfaceXY().y).toBeCloseTo(peerStart.y, 5);

      await act(async () => {
        realWs.undo(true);
        await flush();
      });
      expect(child.getParent()).toBeNull();
      expect(b2.getRelativeToSurfaceXY().x).toBeCloseTo(peerAfter.x, 5);
      expect(b2.getRelativeToSurfaceXY().y).toBeCloseTo(peerAfter.y, 5);

      unmount();
    } finally {
      // Shift focus from child block to the workspace before disposing so it does not leak to later tests.
      Blockly.getFocusManager().focusNode(realWs);
      realWs.dispose();
      await flush();
      window.requestAnimationFrame = prevRAF;
      window.cancelAnimationFrame = prevCAF;
      (SVGElement.prototype as SVGElement & { beginElement?: () => void }).beginElement =
        prevBeginElement;
      (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox = prevBBox;
      (
        SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
      ).getComputedTextLength = prevTextLen;
      HTMLCanvasElement.prototype.getContext = prevGetContext;
    }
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

  it("translates peer SVG roots live during pointer drag (respecting scale) and restores on cancel", () => {
    const { workspace, svg, blocks, emit } = createHarness();
    blocks[0].svgRoot.setAttribute("class", "blocklyDraggable");
    blocks[0].svgRoot.setAttribute("data-id", "b1");
    blocks[0].svgRoot.setAttribute("transform", "translate(20, 20)");
    blocks[1].svgRoot.setAttribute("class", "blocklyDraggable");
    blocks[1].svgRoot.setAttribute("data-id", "b2");
    blocks[1].svgRoot.setAttribute("transform", "translate(140, 20)");
    blocks[2].svgRoot.setAttribute("transform", "translate(400, 300)");
    svg.appendChild(blocks[0].svgRoot);
    svg.appendChild(blocks[1].svgRoot);
    svg.appendChild(blocks[2].svgRoot);
    (workspace as unknown as { scale: number }).scale = 2;

    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      blocks[0].svgRoot.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }),
      );
      window.dispatchEvent(new MouseEvent("pointerup"));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
      blocks[1].svgRoot.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }),
      );
      window.dispatchEvent(new MouseEvent("pointerup"));
      emit({ type: Blockly.Events.CLICK, blockId: "b2" });
    });
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);

    act(() => {
      blocks[0].svgRoot.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, button: 0, clientX: 50, clientY: 50 }),
      );
      // Below drag threshold: no preview transform applied yet.
      window.dispatchEvent(new MouseEvent("pointermove", { clientX: 52, clientY: 52 }));
    });
    expect(blocks[1].svgRoot.getAttribute("transform")).toBe("translate(140, 20)");

    // Simulate Blockly's Gesture calling stopPropagation() on document pointermove.
    const blockMove = (ev: Event) => ev.stopPropagation();
    document.addEventListener("pointermove", blockMove);
    try {
      act(() => {
        const moveEv = new MouseEvent("pointermove", {
          bubbles: true,
          clientX: 150,
          clientY: 90,
        });
        blocks[0].svgRoot.dispatchEvent(moveEv);
      });
      // Screen delta (100, 40) at scale 2 => workspace delta (50, 20).
      expect(blocks[1].svgRoot.getAttribute("transform")).toBe(
        "translate(50, 20) translate(140, 20)",
      );
      expect(blocks[2].svgRoot.getAttribute("transform")).toBe("translate(400, 300)");

      // Escape while Blockly is actively dragging keeps selection and preview intact.
      (workspace as unknown as { isDragging?: () => boolean }).isDragging = () => true;
      act(() => {
        window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
      });
      expect(result.current.selectedIds).toEqual(["b1", "b2"]);
      expect(blocks[1].svgRoot.getAttribute("transform")).toBe(
        "translate(50, 20) translate(140, 20)",
      );

      (workspace as unknown as { isDragging?: () => boolean }).isDragging = () => false;
      act(() => {
        window.dispatchEvent(new MouseEvent("pointercancel"));
      });
      expect(blocks[1].svgRoot.getAttribute("transform")).toBe("translate(140, 20)");
    } finally {
      document.removeEventListener("pointermove", blockMove);
    }
  });

  it("clears multi-selection when dragging an unselected block", () => {
    const { workspace, svg, emit } = createHarness();
    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    act(() => {
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b1" });
      svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
      emit({ type: Blockly.Events.CLICK, blockId: "b2" });
    });
    expect(result.current.selectedIds).toEqual(["b1", "b2"]);

    act(() => {
      emit({ type: Blockly.Events.BLOCK_DRAG, blockId: "b3", isStart: true });
    });
    expect(result.current.selectedIds).toEqual([]);
  });

  it("calls hideChaff on empty-canvas pointerdown and skips right-clicks (including Mac Ctrl-click)", () => {
    const { workspace, injectionDiv, background, emit } = createHarness();
    const hideChaff = vi.fn();
    (workspace as unknown as { hideChaff: () => void }).hideChaff = hideChaff;
    const parentSpy = vi.fn();
    injectionDiv.addEventListener("pointerdown", parentSpy);

    const { result } = renderHook(() => useMultiSelect(workspace, { enabled: true }));

    // Right-click / Mac Ctrl-click should pass straight to Blockly without hiding chaff or starting marquee.
    const isRightSpy = vi.spyOn(Blockly.browserEvents, "isRightButton").mockReturnValue(true);
    try {
      act(() => {
        background.dispatchEvent(
          new MouseEvent("pointerdown", {
            bubbles: true,
            button: 0,
            ctrlKey: true,
            clientX: 10,
            clientY: 10,
          }),
        );
        emit({ type: Blockly.Events.CLICK, blockId: "b1" });
      });
      expect(parentSpy).toHaveBeenCalledTimes(1);
      expect(hideChaff).not.toHaveBeenCalled();
      expect(result.current.selectedIds).toEqual([]);
    } finally {
      isRightSpy.mockRestore();
    }

    // Normal empty-canvas left click stops propagation and calls hideChaff.
    act(() => {
      background.dispatchEvent(
        new MouseEvent("pointerdown", { bubbles: true, button: 0, clientX: 10, clientY: 10 }),
      );
      window.dispatchEvent(new MouseEvent("pointerup", { clientX: 10, clientY: 10 }));
    });
    expect(parentSpy).toHaveBeenCalledTimes(1);
    expect(hideChaff).toHaveBeenCalledTimes(1);
  });

  it("moves peers when dragged block snaps into a connection on drop and keeps selected ancestors anchored", async () => {
    const prevRAF = window.requestAnimationFrame;
    const prevCAF = window.cancelAnimationFrame;
    const prevBBox = (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox;
    const prevTextLen = (
      SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
    ).getComputedTextLength;
    const prevGetContext = HTMLCanvasElement.prototype.getContext;
    const prevBeginElement = (SVGElement.prototype as SVGElement & { beginElement?: () => void })
      .beginElement;

    window.requestAnimationFrame = (cb) => window.setTimeout(() => cb(0), 0);
    window.cancelAnimationFrame = (id) => window.clearTimeout(id);
    (SVGElement.prototype as SVGElement & { beginElement?: () => void }).beginElement = () => {};
    (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox = () =>
      ({ x: 0, y: 0, width: 100, height: 40 }) as DOMRect;
    (
      SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
    ).getComputedTextLength = () => 50;
    HTMLCanvasElement.prototype.getContext = (() => ({
      font: "",
      measureText: (text: string) => ({ width: text.length * 7 }),
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;

    if (!Blockly.Blocks["t_multiselect_stmt"]) {
      Blockly.defineBlocksWithJsonArray([
        {
          type: "t_multiselect_stmt",
          message0: "step",
          previousStatement: null,
          nextStatement: null,
        },
      ]);
    }

    const container = document.createElement("div");
    document.body.appendChild(container);
    const realWs = Blockly.inject(container, {
      move: { drag: true },
      renderer: "zelos",
      grid: { spacing: 20, length: 3, colour: "#ccc", snap: true },
      // Disable Blockly's default remote sound fetches (blockly-demo.appspot.com).
      sounds: false,
    });
    vi.spyOn(realWs.getMetricsManager(), "getViewMetrics").mockReturnValue({
      left: 0,
      top: 0,
      width: 800,
      height: 600,
    });

    const flush = () => new Promise((resolve) => setTimeout(resolve, 40));

    try {
      const target = realWs.newBlock("t_multiselect_stmt", "target");
      target.initSvg();
      target.render();
      target.moveBy(100, 100);

      const dragged = realWs.newBlock("t_multiselect_stmt", "dragged");
      dragged.initSvg();
      dragged.render();
      dragged.moveBy(300, 220);

      const peer = realWs.newBlock("t_multiselect_stmt", "peer");
      peer.initSvg();
      peer.render();
      peer.moveBy(460, 220);

      await flush();

      const { result, unmount } = renderHook(() => useMultiSelect(realWs, { enabled: true }));
      const svg = realWs.getParentSvg();

      const shiftClick = (block: Blockly.BlockSvg) => {
        svg.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, shiftKey: true }));
        window.dispatchEvent(new MouseEvent("pointerup"));
        Blockly.Events.fire(
          new Blockly.Events.Click(block, null, Blockly.Events.ClickTarget.BLOCK),
        );
      };

      // Case 1: Snap dragged selected block beneath an unselected parent.
      await act(async () => {
        shiftClick(dragged);
        shiftClick(peer);
        await flush();
      });
      expect(result.current.selectedIds).toEqual(["dragged", "peer"]);

      const draggedStart = dragged.getRelativeToSurfaceXY().clone();
      const peerStart = peer.getRelativeToSurfaceXY().clone();
      const conn = target.nextConnection!;
      const snapDx = conn.x - draggedStart.x;
      const snapDy = conn.y - draggedStart.y;

      await act(async () => {
        const dragger = new Blockly.dragging.Dragger(dragged, realWs);
        dragger.onDragStart({ clientX: 0, clientY: 0, shiftKey: false, button: 0 } as PointerEvent);
        dragger.onDrag(
          { clientX: snapDx, clientY: snapDy } as PointerEvent,
          new Blockly.utils.Coordinate(snapDx, snapDy),
        );
        dragger.onDragEnd({ clientX: snapDx, clientY: snapDy } as PointerEvent);
        await flush();
      });

      const draggedAfter = dragged.getRelativeToSurfaceXY();
      const peerAfter = peer.getRelativeToSurfaceXY();
      expect(dragged.getParent()?.id).toBe("target");
      expect(peerAfter.x - peerStart.x).toBeCloseTo(draggedAfter.x - draggedStart.x, 5);
      expect(peerAfter.y - peerStart.y).toBeCloseTo(draggedAfter.y - draggedStart.y, 5);

      await act(async () => {
        realWs.undo(false);
        await flush();
      });
      expect(dragged.getParent()).toBeNull();
      expect(dragged.getRelativeToSurfaceXY().x).toBeCloseTo(draggedStart.x, 5);
      expect(dragged.getRelativeToSurfaceXY().y).toBeCloseTo(draggedStart.y, 5);
      expect(peer.getRelativeToSurfaceXY().x).toBeCloseTo(peerStart.x, 5);
      expect(peer.getRelativeToSurfaceXY().y).toBeCloseTo(peerStart.y, 5);

      // Case 2: Snap dragged selected block beneath a selected parent; parent must stay put.
      await act(async () => {
        shiftClick(peer);
        shiftClick(target);
        await flush();
      });
      expect(result.current.selectedIds).toEqual(["dragged", "target"]);

      const targetStart = target.getRelativeToSurfaceXY().clone();
      await act(async () => {
        const dragger = new Blockly.dragging.Dragger(dragged, realWs);
        dragger.onDragStart({ clientX: 0, clientY: 0, shiftKey: false, button: 0 } as PointerEvent);
        dragger.onDrag(
          { clientX: snapDx, clientY: snapDy } as PointerEvent,
          new Blockly.utils.Coordinate(snapDx, snapDy),
        );
        dragger.onDragEnd({ clientX: snapDx, clientY: snapDy } as PointerEvent);
        await flush();
      });

      expect(dragged.getParent()?.id).toBe("target");
      expect(target.getRelativeToSurfaceXY().x).toBeCloseTo(targetStart.x, 5);
      expect(target.getRelativeToSurfaceXY().y).toBeCloseTo(targetStart.y, 5);

      unmount();
    } finally {
      Blockly.getFocusManager().focusNode(realWs);
      realWs.dispose();
      await flush();
      window.requestAnimationFrame = prevRAF;
      window.cancelAnimationFrame = prevCAF;
      (SVGElement.prototype as SVGElement & { beginElement?: () => void }).beginElement =
        prevBeginElement;
      (SVGElement.prototype as SVGElement & { getBBox?: () => DOMRect }).getBBox = prevBBox;
      (
        SVGElement.prototype as SVGElement & { getComputedTextLength?: () => number }
      ).getComputedTextLength = prevTextLen;
      HTMLCanvasElement.prototype.getContext = prevGetContext;
    }
  });

  it("injects a real Blockly workspace without making live network calls", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    try {
      const container = document.createElement("div");
      document.body.appendChild(container);
      const ws = Blockly.inject(container, {
        move: { drag: true },
        renderer: "zelos",
        grid: { spacing: 20, length: 3, colour: "#ccc", snap: true },
        sounds: false,
      });
      expect(fetchMock).not.toHaveBeenCalled();
      ws.dispose();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
