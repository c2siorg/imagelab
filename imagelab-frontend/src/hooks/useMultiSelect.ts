import { useCallback, useEffect, useRef, useState } from "react";
import * as Blockly from "blockly";
import {
  applyBatchMove,
  findIntersectingBlockIds,
  normalizeMarqueeRect,
  type Point,
} from "../utils/multiSelect";

const SELECTED_CLASS = "imagelab-multi-selected";
const MARQUEE_THRESHOLD_PX = 4;

interface UseMultiSelectOptions {
  enabled: boolean;
  readOnly?: boolean;
}

interface DragTracker {
  blockId: string;
  startX: number;
  startY: number;
  appliedDx: number;
  appliedDy: number;
  active: boolean;
  dragGroup?: string;
}

function isEmptyCanvasTarget(target: EventTarget | null, parentSvg: SVGSVGElement): boolean {
  if (target === parentSvg) return true;
  if (!(target instanceof Element)) return false;
  if (
    target.closest(
      ".blocklyDraggable, .blocklyZoom, .blocklyTrash, .blocklyScrollbarHorizontal, .blocklyScrollbarVertical, .blocklyToolboxDiv, .blocklyFlyout, .blocklyWidgetDiv, .blocklyDropDownDiv",
    )
  ) {
    return false;
  }
  return target.classList.contains("blocklyMainBackground");
}

function clearBlocklySingleSelection(): void {
  try {
    const current = Blockly.common?.getSelected?.() as { unselect?: () => void } | null;
    current?.unselect?.();
  } catch {
    // Ignore in headless/mocked environments
  }
}

function isTypingTarget(): boolean {
  const active = document.activeElement;
  if (!active) return false;
  const tag = active.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || (active as HTMLElement).isContentEditable;
}

/**
 * Multi-block selection (Shift/Ctrl/Cmd-click and empty-canvas marquee box)
 * plus group move when dragging any selected block.
 */
export function useMultiSelect(
  workspace: Blockly.WorkspaceSvg | null,
  { enabled, readOnly = false }: UseMultiSelectOptions,
) {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const selectedIdsRef = useRef<string[]>([]);
  selectedIdsRef.current = selectedIds;

  const modifierHeldRef = useRef(false);
  const spaceHeldRef = useRef(false);
  const prevSingleSelectedIdRef = useRef<string | null>(null);
  const dragTrackerRef = useRef<DragTracker | null>(null);
  const applyingBatchMoveRef = useRef(false);

  const clearSelection = useCallback(() => {
    setSelectedIds((prev) => (prev.length === 0 ? prev : []));
  }, []);

  useEffect(() => {
    if (!enabled) {
      clearSelection();
    }
  }, [enabled, clearSelection]);

  useEffect(() => {
    if (!workspace?.rendered) return;
    const selectedSet = new Set(selectedIds);
    for (const block of workspace.getAllBlocks(false)) {
      const svgRoot = (block as Blockly.BlockSvg).getSvgRoot?.();
      svgRoot?.classList.toggle(SELECTED_CLASS, selectedSet.has(block.id));
    }
  }, [workspace, selectedIds]);

  useEffect(() => {
    return () => {
      if (!workspace?.rendered) return;
      for (const block of workspace.getAllBlocks(false)) {
        const svgRoot = (block as Blockly.BlockSvg).getSvgRoot?.();
        svgRoot?.classList.remove(SELECTED_CLASS);
      }
    };
  }, [workspace]);

  useEffect(() => {
    if (!workspace?.rendered || !enabled) return;

    const svg = workspace.getParentSvg?.();
    const injectionDiv = workspace.getInjectionDiv?.();
    if (!svg || !injectionDiv) return;

    let marqueeBox: HTMLDivElement | null = null;
    let marqueeCleanup: (() => void) | null = null;

    const removeMarqueeBox = () => {
      marqueeBox?.remove();
      marqueeBox = null;
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === "Space" && !isTypingTarget()) {
        spaceHeldRef.current = true;
      } else if (e.key === "Escape") {
        clearSelection();
      }
    };

    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === "Space") {
        spaceHeldRef.current = false;
      }
    };

    const onWindowBlur = () => {
      spaceHeldRef.current = false;
      modifierHeldRef.current = false;
    };

    const onPointerDown = (e: PointerEvent) => {
      modifierHeldRef.current = e.shiftKey || e.ctrlKey || e.metaKey;

      const currentSingle = Blockly.common?.getSelected?.();
      prevSingleSelectedIdRef.current =
        currentSingle && currentSingle instanceof Blockly.BlockSvg ? currentSingle.id : null;

      // Leave Space/Alt/middle-drag to Blockly panning
      if (
        e.button !== 0 ||
        e.altKey ||
        spaceHeldRef.current ||
        !isEmptyCanvasTarget(e.target, svg)
      ) {
        return;
      }

      e.stopPropagation();

      const startClient: Point = { x: e.clientX, y: e.clientY };
      const additive = e.shiftKey || e.ctrlKey || e.metaKey;
      const baseIds = additive ? [...selectedIdsRef.current] : [];
      let isDraggingMarquee = false;

      const computeMatchedIds = (clientX: number, clientY: number): string[] => {
        const startWs = Blockly.utils.svgMath.screenToWsCoordinates(
          workspace,
          new Blockly.utils.Coordinate(startClient.x, startClient.y),
        );
        const endWs = Blockly.utils.svgMath.screenToWsCoordinates(
          workspace,
          new Blockly.utils.Coordinate(clientX, clientY),
        );
        const rect = normalizeMarqueeRect(startWs, endWs);
        return findIntersectingBlockIds(workspace.getAllBlocks(false) as Blockly.BlockSvg[], rect);
      };

      const mergeSelection = (matchedIds: string[]): string[] => {
        if (!additive) return matchedIds;
        const merged = new Set(baseIds);
        for (const id of matchedIds) {
          merged.add(id);
        }
        return Array.from(merged);
      };

      const updateMarqueeVisual = (clientX: number, clientY: number) => {
        if (!marqueeBox) {
          marqueeBox = document.createElement("div");
          marqueeBox.className = "imagelab-marquee-box";
          marqueeBox.setAttribute("data-testid", "workspace-marquee-box");
          injectionDiv.appendChild(marqueeBox);
        }
        const bounds = injectionDiv.getBoundingClientRect();
        const left = Math.min(startClient.x, clientX) - bounds.left;
        const top = Math.min(startClient.y, clientY) - bounds.top;
        const width = Math.abs(clientX - startClient.x);
        const height = Math.abs(clientY - startClient.y);
        marqueeBox.style.left = `${left}px`;
        marqueeBox.style.top = `${top}px`;
        marqueeBox.style.width = `${width}px`;
        marqueeBox.style.height = `${height}px`;
      };

      const onPointerMove = (moveEvent: PointerEvent) => {
        const dx = moveEvent.clientX - startClient.x;
        const dy = moveEvent.clientY - startClient.y;
        if (!isDraggingMarquee && Math.hypot(dx, dy) >= MARQUEE_THRESHOLD_PX) {
          isDraggingMarquee = true;
          clearBlocklySingleSelection();
        }
        if (!isDraggingMarquee) return;

        updateMarqueeVisual(moveEvent.clientX, moveEvent.clientY);
        const matched = computeMatchedIds(moveEvent.clientX, moveEvent.clientY);
        setSelectedIds(mergeSelection(matched));
      };

      const finishMarquee = (endEvent?: PointerEvent) => {
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", finishMarquee);
        window.removeEventListener("pointercancel", finishMarquee);
        marqueeCleanup = null;
        removeMarqueeBox();

        if (!isDraggingMarquee) {
          clearBlocklySingleSelection();
          if (!additive) {
            clearSelection();
          }
          return;
        }

        if (endEvent) {
          const matched = computeMatchedIds(endEvent.clientX, endEvent.clientY);
          setSelectedIds(mergeSelection(matched));
        }
        clearBlocklySingleSelection();
      };

      window.addEventListener("pointermove", onPointerMove);
      window.addEventListener("pointerup", finishMarquee);
      window.addEventListener("pointercancel", finishMarquee);
      marqueeCleanup = () => {
        window.removeEventListener("pointermove", onPointerMove);
        window.removeEventListener("pointerup", finishMarquee);
        window.removeEventListener("pointercancel", finishMarquee);
        removeMarqueeBox();
      };
    };

    const workspaceListener = (event: Blockly.Events.Abstract) => {
      if (event.type === Blockly.Events.CLICK) {
        const click = event as Blockly.Events.Click;
        if (!click.blockId) {
          if (!modifierHeldRef.current) {
            clearSelection();
          }
          return;
        }

        if (!modifierHeldRef.current) {
          clearSelection();
          return;
        }

        const clickedId = click.blockId;
        const seedSingleId = prevSingleSelectedIdRef.current;
        setSelectedIds((prev) => {
          const base =
            prev.length === 0 && seedSingleId && seedSingleId !== clickedId ? [seedSingleId] : prev;
          return base.includes(clickedId)
            ? base.filter((x) => x !== clickedId)
            : [...base, clickedId];
        });
        clearBlocklySingleSelection();
        return;
      }

      if (event.type === Blockly.Events.BLOCK_DRAG && !readOnly) {
        const drag = event as Blockly.Events.BlockDrag;
        if (!drag.blockId) return;

        if (drag.isStart) {
          if (selectedIdsRef.current.includes(drag.blockId)) {
            const block = workspace.getBlockById(drag.blockId);
            if (block) {
              const xy = block.getRelativeToSurfaceXY();
              dragTrackerRef.current = {
                blockId: drag.blockId,
                startX: xy.x,
                startY: xy.y,
                appliedDx: 0,
                appliedDy: 0,
                active: true,
              };
            }
          } else {
            dragTrackerRef.current = null;
          }
        } else if (dragTrackerRef.current?.blockId === drag.blockId) {
          dragTrackerRef.current.active = false;
        }
        return;
      }

      if (event.type === Blockly.Events.BLOCK_MOVE && !applyingBatchMoveRef.current && !readOnly) {
        const move = event as Blockly.Events.BlockMove;
        const tracker = dragTrackerRef.current;
        if (!tracker || move.blockId !== tracker.blockId) return;

        // Ignore non-drag moves (e.g. undo/redo)
        const reasons = move.reason ?? [];
        const isDragMove =
          reasons.includes("drag") || reasons.includes("snap") || reasons.includes("bump");
        if (!isDragMove) {
          dragTrackerRef.current = null;
          return;
        }
        if (tracker.dragGroup && move.group && move.group !== tracker.dragGroup) {
          dragTrackerRef.current = null;
          return;
        }
        if (!tracker.dragGroup && move.group) {
          tracker.dragGroup = move.group;
        }

        const draggedBlock = workspace.getBlockById(tracker.blockId);
        if (!draggedBlock) {
          dragTrackerRef.current = null;
          return;
        }

        const currXY = draggedBlock.getRelativeToSurfaceXY();
        const deltaDx = currXY.x - tracker.startX - tracker.appliedDx;
        const deltaDy = currXY.y - tracker.startY - tracker.appliedDy;

        if (deltaDx !== 0 || deltaDy !== 0) {
          tracker.appliedDx += deltaDx;
          tracker.appliedDy += deltaDy;
          applyingBatchMoveRef.current = true;
          try {
            applyBatchMove(
              workspace,
              selectedIdsRef.current,
              draggedBlock,
              deltaDx,
              deltaDy,
              move.group,
            );
          } finally {
            applyingBatchMoveRef.current = false;
          }
        }
        return;
      }

      if (event.type === Blockly.Events.BLOCK_DELETE) {
        const gone = new Set((event as Blockly.Events.BlockDelete).ids ?? []);
        if (gone.size > 0) {
          setSelectedIds((prev) => prev.filter((id) => !gone.has(id)));
        }
      }
    };

    svg.addEventListener("pointerdown", onPointerDown, true);
    workspace.addChangeListener(workspaceListener);
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onWindowBlur);

    return () => {
      marqueeCleanup?.();
      svg.removeEventListener("pointerdown", onPointerDown, true);
      workspace.removeChangeListener(workspaceListener);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onWindowBlur);
      dragTrackerRef.current = null;
    };
  }, [workspace, enabled, readOnly, clearSelection]);

  return { selectedIds, clearSelection };
}
