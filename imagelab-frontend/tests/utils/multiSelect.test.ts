/**
 * @vitest-environment jsdom
 */
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import * as Blockly from "blockly";
import { setupBlocklyFields } from "../../src/blockly-setup";
import { registerAllBlocks } from "../../src/blocks/definitions";
import {
  applyBatchMove,
  findIntersectingBlockIds,
  getIndependentMoveRoots,
  normalizeMarqueeRect,
} from "../../src/utils/multiSelect";

let workspace: Blockly.Workspace;

beforeAll(() => {
  setupBlocklyFields();
  registerAllBlocks();
});

beforeEach(() => {
  workspace = new Blockly.Workspace();
});

afterEach(() => {
  workspace.dispose();
});

describe("normalizeMarqueeRect", () => {
  it("normalizes drag coordinates regardless of drag direction", () => {
    const rect = normalizeMarqueeRect({ x: 150, y: 200 }, { x: 40, y: 80 });
    expect(rect.left).toBe(40);
    expect(rect.right).toBe(150);
    expect(rect.top).toBe(80);
    expect(rect.bottom).toBe(200);
  });
});

describe("findIntersectingBlockIds", () => {
  const makeFakeSvgBlock = (
    id: string,
    rect: Blockly.utils.Rect,
    opts: { insertionMarker?: boolean; flyout?: boolean; fullRect?: Blockly.utils.Rect } = {},
  ) =>
    ({
      id,
      isInsertionMarker: () => Boolean(opts.insertionMarker),
      isInFlyout: Boolean(opts.flyout),
      getBoundingRectangleWithoutChildren: () => rect,
      getBoundingRectangle: () => opts.fullRect ?? rect,
    }) as unknown as Blockly.BlockSvg;

  it("selects only blocks whose own bounds intersect the marquee rectangle", () => {
    const parent = makeFakeSvgBlock("parent", new Blockly.utils.Rect(10, 50, 10, 100), {
      fullRect: new Blockly.utils.Rect(10, 160, 10, 100),
    });
    const child = makeFakeSvgBlock("child", new Blockly.utils.Rect(110, 160, 10, 100));
    const outside = makeFakeSvgBlock("outside", new Blockly.utils.Rect(300, 350, 300, 380));
    const marker = makeFakeSvgBlock("marker", new Blockly.utils.Rect(110, 160, 10, 100), {
      insertionMarker: true,
    });
    const flyout = makeFakeSvgBlock("flyout", new Blockly.utils.Rect(110, 160, 10, 100), {
      flyout: true,
    });

    const marquee = normalizeMarqueeRect({ x: 5, y: 120 }, { x: 80, y: 150 });
    expect(findIntersectingBlockIds([parent, child, outside, marker, flyout], marquee)).toEqual([
      "child",
    ]);
  });
});

describe("getIndependentMoveRoots and applyBatchMove", () => {
  it("moves disconnected selected blocks preserving relative offsets in one undo group", () => {
    const a = workspace.newBlock("blurring_applygaussianblur", "a");
    const b = workspace.newBlock("blurring_applyblur", "b");
    const c = workspace.newBlock("imageconversions_grayimage", "c");
    a.moveBy(10, 20);
    b.moveBy(110, 70);
    c.moveBy(250, 300);

    const setGroupSpy = vi.spyOn(Blockly.Events, "setGroup");

    a.moveBy(40, -10, ["drag"]);
    applyBatchMove(workspace, ["a", "b"], a, 40, -10, "drag-group");

    expect(a.getRelativeToSurfaceXY()).toEqual(new Blockly.utils.Coordinate(50, 10));
    expect(b.getRelativeToSurfaceXY()).toEqual(new Blockly.utils.Coordinate(150, 60));
    expect(c.getRelativeToSurfaceXY()).toEqual(new Blockly.utils.Coordinate(250, 300));
    expect(setGroupSpy).toHaveBeenCalledWith("drag-group");
    expect(Blockly.Events.getGroup()).toBe("");
    setGroupSpy.mockRestore();
  });

  it("does not double-move a connected child when both parent and child are selected", () => {
    const dragged = workspace.newBlock("imageconversions_grayimage", "dragged");
    const parent = workspace.newBlock("blurring_applygaussianblur", "parent");
    const child = workspace.newBlock("blurring_applyblur", "child");

    dragged.moveBy(10, 10);
    parent.moveBy(100, 100);
    parent.nextConnection!.connect(child.previousConnection!);

    const roots = getIndependentMoveRoots(workspace, ["dragged", "parent", "child"], dragged);
    expect(roots.map((r) => r.id)).toEqual(["parent"]);

    applyBatchMove(workspace, ["dragged", "parent", "child"], dragged, 30, 50);
    expect(parent.getRelativeToSurfaceXY()).toEqual(new Blockly.utils.Coordinate(130, 150));
    expect(child.getParent()?.id).toBe("parent");
  });

  it("unplugs a selected child from an unselected parent before moving without throwing", () => {
    const dragged = workspace.newBlock("imageconversions_grayimage", "dragged");
    const unselectedParent = workspace.newBlock("blurring_applygaussianblur", "unselected-parent");
    const selectedChild = workspace.newBlock("blurring_applyblur", "selected-child");

    dragged.moveBy(10, 10);
    unselectedParent.moveBy(100, 100);
    unselectedParent.nextConnection!.connect(selectedChild.previousConnection!);

    const beforeChild = selectedChild.getRelativeToSurfaceXY().clone();
    applyBatchMove(workspace, ["dragged", "selected-child"], dragged, 25, 35);

    expect(selectedChild.getParent()).toBeNull();
    expect(selectedChild.getRelativeToSurfaceXY()).toEqual(
      new Blockly.utils.Coordinate(beforeChild.x + 25, beforeChild.y + 35),
    );
  });

  it("excludes a selected parent or selected ancestor when the dragged block is connected under it", () => {
    const selectedRoot = workspace.newBlock("blurring_applygaussianblur", "selected-root");
    const unselectedMid = workspace.newBlock("blurring_applyblur", "unselected-mid");
    const dragged = workspace.newBlock("blurring_applyblur", "dragged");
    const freePeer = workspace.newBlock("imageconversions_grayimage", "free-peer");

    selectedRoot.moveBy(20, 20);
    selectedRoot.nextConnection!.connect(unselectedMid.previousConnection!);
    unselectedMid.nextConnection!.connect(dragged.previousConnection!);
    freePeer.moveBy(250, 20);

    const roots = getIndependentMoveRoots(
      workspace,
      ["selected-root", "dragged", "free-peer"],
      dragged,
    );
    expect(roots.map((r) => r.id)).toEqual(["free-peer"]);

    const directRoots = getIndependentMoveRoots(workspace, ["unselected-mid", "dragged"], dragged);
    expect(directRoots).toEqual([]);
  });
});
