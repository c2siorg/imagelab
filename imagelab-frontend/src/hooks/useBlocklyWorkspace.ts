import { useRef, useEffect, useState, useCallback } from "react";
import * as Blockly from "blockly";
import "@blockly/field-angle";
import "@blockly/field-colour";
import "@blockly/field-slider";
import { WorkspaceSearch } from "@blockly/plugin-workspace-search";
import { usePipelineStore } from "../store/pipelineStore";
import { useMacroStore, registerMacroBlocksFromDefinitions } from "../store/useMacroStore";
import { imagelabTheme, imagelabThemeDark } from "../blocks/theme";
import { SINGLETON_BLOCK_TYPES } from "../utils/blockLimits";
import { markWorkspaceTearingDown } from "../blocks/extensions/readImageExtension";
import { migrateWorkspaceJson } from "../utils/workspaceMigrations";
import { resetReadImageLabels } from "../utils/workspaceLoad";
import { getShareTokenFromUrl } from "../utils/shareUrl";
import { loadPersistedImageState } from "./imagePersistence";
import {
  clearPersistedWorkspace,
  loadPersistedWorkspaceState,
  saveWorkspaceState,
} from "./workspacePersistence";
import { BLOCKLY_MEDIA_URL } from "../blocklyMedia";

const SAVE_DEBOUNCE_MS = 500;

const SNAP_RADIUS = 48;
const CONNECTING_SNAP_RADIUS = 68;

Blockly.config.snapRadius = SNAP_RADIUS;
Blockly.config.connectingSnapRadius = CONNECTING_SNAP_RADIUS;

const MUTATING_EVENTS = new Set<string>([
  Blockly.Events.BLOCK_CREATE,
  Blockly.Events.BLOCK_DELETE,
  Blockly.Events.BLOCK_CHANGE,
  Blockly.Events.BLOCK_MOVE,
]);

type WorkspaceState = ReturnType<typeof Blockly.serialization.workspaces.save>;

function isShareOpen(): boolean {
  return usePipelineStore.getState().shareToken !== null;
}

interface UseBlocklyWorkspaceOptions {
  isDark?: boolean;
  readOnly?: boolean;
  hasShareToken?: boolean;
}

export function useBlocklyWorkspace({
  isDark = false,
  readOnly = false,
  hasShareToken = false,
}: UseBlocklyWorkspaceOptions = {}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const workspaceRef = useRef<Blockly.WorkspaceSvg | null>(null);
  const resizeObserverRef = useRef<ResizeObserver | null>(null);
  const saveTimeoutRef = useRef<number | null>(null);
  // While a share link is open the workspace holds someone else's pipeline, so it is
  // kept here across a rebuild instead of overwriting the user's own saved workspace.
  const sharedStateRef = useRef<WorkspaceState | null>(null);
  const [workspace, setWorkspace] = useState<Blockly.WorkspaceSvg | null>(null);
  const setSelectedBlock = usePipelineStore((s) => s.setSelectedBlock);
  const setActiveStep = usePipelineStore((s) => s.setActiveStep);
  const setWorkspaceDirty = usePipelineStore((s) => s.setWorkspaceDirty);
  const setPipelineStepCount = usePipelineStore((s) => s.setPipelineStepCount);
  const updateBlockStats = usePipelineStore((s) => s.updateBlockStats);

  // Holds the latest theme without making initWorkspace re-run
  const isDarkRef = useRef(isDark);

  // Swap Blockly theme when dark mode changes (no rebuild)
  useEffect(() => {
    isDarkRef.current = isDark;
    const ws = workspaceRef.current;
    if (!ws) return;
    ws.setTheme(isDark ? imagelabThemeDark : imagelabTheme);

    // Grid colour is only set on creation, so update the grid lines by hand
    const patternId = ws.getGrid()?.getPatternId();
    if (patternId) {
      document
        .getElementById(patternId)
        ?.querySelectorAll("line")
        .forEach((line) => line.setAttribute("stroke", isDark ? "#263040" : "#E5E7EB"));
    }
  }, [isDark]);

  const initWorkspace = useCallback(() => {
    if (!containerRef.current || workspaceRef.current) return;

    Blockly.config.snapRadius = 48;
    Blockly.config.connectingSnapRadius = 68;

    const cachedMacros = useMacroStore.getState().macros;
    registerMacroBlocksFromDefinitions(cachedMacros);

    const ws = Blockly.inject(containerRef.current, {
      readOnly,
      // Show "Disable Block" in the right-click menu; disabled blocks are skipped when running
      disable: true,
      media: BLOCKLY_MEDIA_URL,
      move: {
        scrollbars: true,
        drag: true,
        wheel: true,
      },
      trashcan: true,
      renderer: "zelos",
      theme: isDarkRef.current ? imagelabThemeDark : imagelabTheme,
      grid: {
        spacing: 20,
        length: 3,
        colour: isDarkRef.current ? "#263040" : "#E5E7EB",
        snap: true,
      },
      zoom: {
        controls: true,
        wheel: true,
        startScale: 1.0,
        maxScale: 3.0,
        minScale: 0.3,
        scaleSpeed: 1.2,
        pinch: true,
      },
    });

    const persistedState = sharedStateRef.current ?? loadPersistedWorkspaceState<WorkspaceState>();
    sharedStateRef.current = null;
    if (persistedState) {
      try {
        Blockly.serialization.workspaces.load(migrateWorkspaceJson(persistedState), ws);
      } catch (err) {
        console.warn("[ImageLab] Failed to restore workspace state; clearing persisted data.", err);
        clearPersistedWorkspace();
      }
    }

    const persistedImage =
      readOnly || isShareOpen() || hasShareToken ? null : loadPersistedImageState();
    if (persistedImage) {
      usePipelineStore
        .getState()
        .setOriginalImage(persistedImage.image, persistedImage.format, persistedImage.filename);
    } else {
      // The filename label is saved with the workspace, but an image that was too
      // large to persist is not, so don't show the name of an image that is gone.
      resetReadImageLabels(ws);
    }

    ws.addChangeListener((event: Blockly.Events.Abstract) => {
      if (event.type === Blockly.Events.SELECTED) {
        const selectedEvent = event as Blockly.Events.Selected;
        if (selectedEvent.newElementId) {
          const block = ws.getBlockById(selectedEvent.newElementId);
          if (block) {
            setSelectedBlock(block.type, block.tooltip as string);

            // Only trigger inspect on manual canvas block clicks to avoid interfering with step card selection
            const matchingStep = usePipelineStore
              .getState()
              .stepResults.find((step) => step.block_id === block.id);
            if (matchingStep) {
              const state = usePipelineStore.getState();
              const isCurrentStep =
                state.activeStepBlockId === matchingStep.block_id &&
                state.activeStepIndex === matchingStep.index;
              if (state.isInspectingStep || (isCurrentStep && state.activeStepAnalysis)) {
                setActiveStep(matchingStep.block_id ?? null, matchingStep.index);
              }
            }
          }
        } else {
          setSelectedBlock(null, null);
        }
      }

      if (event.type === Blockly.Events.BLOCK_CREATE) {
        const { blockId } = event as Blockly.Events.BlockCreate;
        const block = blockId ? ws.getBlockById(blockId) : null;
        if (
          block &&
          SINGLETON_BLOCK_TYPES.has(block.type) &&
          ws.getBlocksByType(block.type).length > 1
        ) {
          block.dispose(false);
        }
      }

      if (
        event.type === Blockly.Events.BLOCK_CREATE ||
        event.type === Blockly.Events.BLOCK_DELETE
      ) {
        updateBlockStats(ws);
      }

      if (!event.isUiEvent && MUTATING_EVENTS.has(event.type)) {
        setPipelineStepCount(null);
        if (usePipelineStore.getState().stepResults.length > 0) {
          setWorkspaceDirty(true);
        }
        if (saveTimeoutRef.current !== null) {
          window.clearTimeout(saveTimeoutRef.current);
        }
        saveTimeoutRef.current = window.setTimeout(() => {
          if (isShareOpen() || getShareTokenFromUrl() !== null) return;
          const state = Blockly.serialization.workspaces.save(ws);
          saveWorkspaceState(state);
        }, SAVE_DEBOUNCE_MS);
      }
    });

    new WorkspaceSearch(ws).init();

    workspaceRef.current = ws;
    setWorkspace(ws);
    useMacroStore.getState().setWorkspace(ws);

    // Ensure initial SVG metrics calculation
    Blockly.svgResize(ws);

    if (containerRef.current && typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(() => {
        if (workspaceRef.current) {
          Blockly.svgResize(workspaceRef.current);
        }
      });
      observer.observe(containerRef.current);
      resizeObserverRef.current = observer;
    }
    updateBlockStats(ws);
  }, [
    hasShareToken,
    readOnly,
    setActiveStep,
    setPipelineStepCount,
    setSelectedBlock,
    setWorkspaceDirty,
    updateBlockStats,
  ]);

  // Entering or leaving a shared read-only view rebuilds the workspace for a
  // different pipeline, so the previous image must not carry over. This runs
  // before the init effect below, so nothing stale is restored from storage.
  const prevReadOnlyRef = useRef(readOnly);
  useEffect(() => {
    if (prevReadOnlyRef.current === readOnly) return;
    prevReadOnlyRef.current = readOnly;
    usePipelineStore.getState().clearImageInMemory();
  }, [readOnly]);

  useEffect(() => {
    initWorkspace();
    return () => {
      if (resizeObserverRef.current) {
        resizeObserverRef.current.disconnect();
        resizeObserverRef.current = null;
      }
      if (saveTimeoutRef.current !== null) {
        window.clearTimeout(saveTimeoutRef.current);
        saveTimeoutRef.current = null;
      }
      if (workspaceRef.current) {
        const state = Blockly.serialization.workspaces.save(workspaceRef.current);
        if (isShareOpen() || getShareTokenFromUrl() !== null) {
          sharedStateRef.current = state;
        } else {
          saveWorkspaceState(state);
        }
        markWorkspaceTearingDown(workspaceRef.current);
        workspaceRef.current.dispose();
        workspaceRef.current = null;
        setWorkspace(null);
        useMacroStore.getState().setWorkspace(null);
      }
    };
  }, [initWorkspace]);

  return { containerRef, workspace };
}
