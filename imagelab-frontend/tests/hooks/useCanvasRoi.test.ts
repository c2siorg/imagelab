/**
 * @vitest-environment jsdom
 */

import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useCanvasRoi } from "../../src/hooks/useCanvasRoi";
import type { BoundingBox, Point, ResizeHandle } from "../../src/utils/roiCoordinates";

const IMAGE = { width: 800, height: 600 };

/** Mounts the hook over an image shown at its natural size, so pointer and image pixels match. */
function setup(aspectRatio: number, initialBox: BoundingBox | null = null) {
  const container = document.createElement("div");
  container.getBoundingClientRect = () => new DOMRect(0, 0, IMAGE.width, IMAGE.height);
  const hook = renderHook(() =>
    useCanvasRoi({
      naturalDimensions: IMAGE,
      containerRef: { current: container },
      initialBox,
    }),
  );
  act(() => hook.result.current.setAspectRatio(aspectRatio));
  return hook;
}

function movePointer({ x, y }: Point) {
  act(() => {
    window.dispatchEvent(new MouseEvent("pointermove", { clientX: x, clientY: y }));
  });
}

describe("useCanvasRoi with a locked aspect ratio", () => {
  afterEach(cleanup);

  const box = { x1: 300, y1: 200, x2: 400, y2: 300 };

  // Every drag moves the pointer unevenly, so the ratio has to correct one side.
  it.each<[ResizeHandle, Point, BoundingBox]>([
    ["se", { x: 500, y: 350 }, { x1: 300, y1: 200, x2: 450, y2: 350 }],
    ["nw", { x: 200, y: 150 }, { x1: 250, y1: 150, x2: 400, y2: 300 }],
    ["ne", { x: 500, y: 150 }, { x1: 300, y1: 150, x2: 450, y2: 300 }],
    ["sw", { x: 200, y: 350 }, { x1: 250, y1: 200, x2: 400, y2: 350 }],
    ["e", { x: 480, y: 250 }, { x1: 300, y1: 200, x2: 480, y2: 380 }],
    ["w", { x: 220, y: 250 }, { x1: 220, y1: 200, x2: 400, y2: 380 }],
    ["s", { x: 350, y: 380 }, { x1: 300, y1: 200, x2: 480, y2: 380 }],
    ["n", { x: 350, y: 120 }, { x1: 300, y1: 120, x2: 480, y2: 300 }],
  ])("resizes from the %s handle and keeps the opposite side in place", (handle, to, expected) => {
    const { result } = setup(1, box);

    act(() => result.current.startResizing(handle, 0, 0));
    movePointer(to);

    expect(result.current.roiBox).toEqual(expected);
  });

  it("keeps the ratio when a side handle would push the box past the image border", () => {
    const { result } = setup(1, { x1: 300, y1: 450, x2: 400, y2: 550 });

    act(() => result.current.startResizing("e", 400, 500));
    movePointer({ x: 700, y: 500 });

    expect(result.current.roiBox).toEqual({ x1: 300, y1: 450, x2: 450, y2: 600 });
  });

  it.each<[string, Point, BoundingBox]>([
    ["down and right", { x: 500, y: 350 }, { x1: 300, y1: 200, x2: 450, y2: 350 }],
    ["up and left", { x: 100, y: 150 }, { x1: 250, y1: 150, x2: 300, y2: 200 }],
    ["up and right", { x: 500, y: 150 }, { x1: 300, y1: 150, x2: 350, y2: 200 }],
    ["down and left", { x: 100, y: 250 }, { x1: 250, y1: 200, x2: 300, y2: 250 }],
  ])("draws a new box %s from where the drag started", (_direction, to, expected) => {
    const { result } = setup(1);

    act(() => result.current.startCreation(300, 200));
    movePointer(to);

    expect(result.current.roiBox).toEqual(expected);
  });

  it("refuses to apply ROI coordinates to a read-only workspace", () => {
    const mockBlock = {
      type: "geometric_cropimage",
      setFieldValue: () => {
        throw new Error("setFieldValue should not be called on a read-only workspace");
      },
    };
    const workspace = {
      isReadOnly: () => true,
      getAllBlocks: () => [mockBlock],
    } as unknown as import("blockly").WorkspaceSvg;

    const { result } = setup(1, { x1: 10, y1: 20, x2: 110, y2: 120 });
    const outcome = result.current.applyRoiToBlock(workspace);

    expect(outcome.success).toBe(false);
    expect(outcome.message).toMatch(/read-only/i);
  });
});
