import { useState, useEffect, useCallback, useRef } from "react";
import * as Blockly from "blockly";
import {
  ChevronDown,
  FilePlus,
  Download,
  Undo2,
  Redo2,
  Play,
  Loader2,
  Share2,
  Keyboard,
  Save,
  FolderOpen,
  FileDown,
  FileCode,
  FileUp,
  History,
  Clock,
  Layers,
  Grid3x3,
  FolderPlus,
  MousePointer2,
  Wrench,
  X,
} from "lucide-react";
import { usePipelineStore } from "../store/pipelineStore";
import { exportPipelineAsPython } from "../api/pipeline";
import { extractExecutableGraph } from "../hooks/usePipeline";
import { useKeyboardShortcuts } from "../hooks/useKeyboardShortcuts";
import { useMultiSelect } from "../hooks/useMultiSelect";
import { usePipelineRun } from "../hooks/usePipelineRun";
import { getSelectedBlocks, getBlocksBetween } from "../utils/extractMacroGraph";
import { loadWorkspaceState } from "../utils/workspaceLoad";
import { downloadHref } from "../utils/download";
import {
  buildPipelineFile,
  parsePipelineFile,
  pipelineFileName,
  readFileText,
  serializePipelineFile,
} from "../utils/pipelineFile";
import type { PipelineFile } from "../utils/pipelineFile";
import SharePipelineModal from "./SharePipelineModal";
import KeyboardShortcutsModal from "./KeyboardShortcutsModal";
import SavePipelineModal from "./SavePipelineModal";
import LoadPipelineModal from "./LoadPipelineModal";
import VersionHistoryModal from "./VersionHistoryModal";
import ExecutionHistoryModal from "./ExecutionHistoryModal";
import BatchProcessingModal from "./BatchProcessingModal";
import ParameterSweepModal from "./Sweep/ParameterSweepModal";
import CreateMacroModal from "./modals/CreateMacroModal";
import ConfirmDialog from "./ConfirmDialog";
import ValidationWarningModal from "./ValidationWarningModal";

/** Three-phase selection state for 2-click macro range picking. */
type SelectionPhase = "idle" | "selecting" | "waitingForEnd";

interface ToolbarProps {
  workspace: Blockly.WorkspaceSvg | null;
}

// Detect macOS to show Cmd vs Ctrl in tooltips
const isMac =
  typeof navigator !== "undefined" && /mac/i.test(navigator.platform || navigator.userAgent);
const mod = isMac ? "⌘" : "Ctrl+";

export default function Toolbar({ workspace }: ToolbarProps) {
  const {
    originalImage,
    imageFormat,
    processedImage,
    isExecuting,
    workspaceDirty,
    setError,
    reset,
    blockCount,
    uniqueBlockTypes,
    pipelineStepCount,
    categoryCounts,
    complexity,
    currentPipelineId,
    currentPipelineName,
    currentVersionNumber,
    setCurrentPipeline,
    isReadOnly,
    clearShareContext,
  } = usePipelineStore();

  const [showShareModal, setShowShareModal] = useState(false);
  const [showShortcutsModal, setShowShortcutsModal] = useState(false);
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [showLoadModal, setShowLoadModal] = useState(false);
  const [showVersionModal, setShowVersionModal] = useState(false);
  const [showExecutionHistoryModal, setShowExecutionHistoryModal] = useState(false);
  const [showBatchModal, setShowBatchModal] = useState(false);
  const [showSweepModal, setShowSweepModal] = useState(false);
  const [showCreateMacroModal, setShowCreateMacroModal] = useState(false);
  const [showNewWorkspaceConfirm, setShowNewWorkspaceConfirm] = useState(false);
  const { run: handleRun, validationModalProps } = usePipelineRun(workspace);

  // ── Pipeline file import ───────────────────────────────────────────────────
  const importInputRef = useRef<HTMLInputElement>(null);
  const [importError, setImportError] = useState<string | null>(null);
  // A parsed file waiting for the user to confirm replacing a non-empty workspace
  const [pendingImport, setPendingImport] = useState<PipelineFile | null>(null);
  const [isExportingPython, setIsExportingPython] = useState(false);
  const [openMenu, setOpenMenu] = useState<"file" | "tools" | "export" | null>(null);
  const menuContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!openMenu) return;
    const onPointerDown = (e: MouseEvent) => {
      if (menuContainerRef.current && !menuContainerRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpenMenu(null);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [openMenu]);

  // ── Fallback single-click selection (used outside range-selection mode) ────
  const [selectedBlocks, setSelectedBlocks] = useState<Blockly.Block[]>([]);

  // ── 2-click range selection state machine ─────────────────────────────────
  const [selectionPhase, setSelectionPhase] = useState<SelectionPhase>("idle");
  const [startBlock, setStartBlock] = useState<Blockly.Block | null>(null);
  const [rangeBlocks, setRangeBlocks] = useState<Blockly.Block[]>([]);
  const [rangeError, setRangeError] = useState<string | null>(null);

  const resetSelectionState = useCallback(() => {
    setSelectionPhase("idle");
    setStartBlock(null);
    setRangeBlocks([]);
    setRangeError(null);
  }, []);

  // ── Fallback workspace selection listener (active only in idle mode) ───────
  useEffect(() => {
    if (!workspace) {
      setSelectedBlocks([]);
      return;
    }

    const updateSelection = () => {
      const blocks = getSelectedBlocks(workspace);
      setSelectedBlocks(blocks);
    };

    updateSelection();

    const listener = (event: Blockly.Events.Abstract) => {
      if (
        event.type === Blockly.Events.SELECTED ||
        event.type === Blockly.Events.BLOCK_CHANGE ||
        event.type === Blockly.Events.BLOCK_MOVE ||
        event.type === Blockly.Events.BLOCK_CREATE ||
        event.type === Blockly.Events.BLOCK_DELETE
      ) {
        updateSelection();
      }
    };

    workspace.addChangeListener(listener);
    return () => {
      workspace.removeChangeListener(listener);
    };
  }, [workspace]);

  // ── Range selection: workspace CLICK listener ──────────────────────────────
  useEffect(() => {
    if (!workspace || selectionPhase === "idle") return;

    const handleClick = (event: Blockly.Events.Abstract) => {
      // Only respond to block clicks — Blockly.Events.CLICK on a blockId
      if (event.type !== Blockly.Events.CLICK) return;
      const clickEvent = event as Blockly.Events.Click;
      const blockId = clickEvent.blockId;
      if (!blockId) return;

      const clicked = workspace.getBlockById(blockId);
      if (!clicked) return;

      if (selectionPhase === "selecting") {
        // Phase 1 → 2: store start block and provide visual feedback
        setStartBlock(clicked);
        setRangeError(null);
        try {
          clicked.select();
        } catch {
          // select() may not exist in all Blockly versions; safe to ignore
        }
        setSelectionPhase("waitingForEnd");
      } else if (selectionPhase === "waitingForEnd") {
        // Phase 2 → idle: compute range and validate
        if (!startBlock) return;

        if (clicked.id === startBlock.id) {
          // Same block clicked twice — treat as accidental; require a different end block
          setRangeError("Please click a different block as the end block.");
          return;
        }

        try {
          const blocks = getBlocksBetween(startBlock, clicked);
          setRangeBlocks(blocks);
          setRangeError(null);
        } catch (err) {
          setRangeError(err instanceof Error ? err.message : "Invalid block range.");
          setRangeBlocks([]);
        }
        // Return to idle regardless of success/failure — user sees result in toolbar
        setSelectionPhase("idle");
        setStartBlock(null);
      }
    };

    workspace.addChangeListener(handleClick);
    return () => workspace.removeChangeListener(handleClick);
  }, [workspace, selectionPhase, startBlock]);

  const handleNew = () => {
    setShowNewWorkspaceConfirm(true);
  };

  const confirmNewWorkspace = () => {
    reset();
    clearShareContext();
    if (workspace) {
      workspace.clear();
    }
    validationModalProps.onCancel(); // drop any graph held for the validation prompt
    setShowNewWorkspaceConfirm(false);
  };

  const handleDownload = () => {
    if (!processedImage) return;
    downloadHref(`data:image/${imageFormat};base64,${processedImage}`, `processed.${imageFormat}`);
  };

  const handleExport = () => {
    if (!workspace) return;
    const file = buildPipelineFile(workspace, currentPipelineName);
    downloadHref(
      `data:application/json;charset=utf-8,${encodeURIComponent(serializePipelineFile(file))}`,
      pipelineFileName(file.name),
    );
  };

  const handleExportPython = async () => {
    if (!workspace) return;
    try {
      setIsExportingPython(true);
      const graph = extractExecutableGraph(workspace);
      const pipelineName = currentPipelineName || "pipeline";
      const result = await exportPipelineAsPython({
        graph,
        pipeline_name: pipelineName,
      });

      if (result.unsupported_operators && result.unsupported_operators.length > 0) {
        alert(
          `Note: The following operators cannot be directly translated and were commented in the script: ${result.unsupported_operators.join(", ")}`,
        );
      }

      downloadHref(
        `data:text/x-python;charset=utf-8,${encodeURIComponent(result.code)}`,
        result.filename || "pipeline.py",
      );
    } catch (err) {
      const reason = err instanceof Error ? err.message : String(err);
      setError(`Failed to export Python script: ${reason}`);
    } finally {
      setIsExportingPython(false);
    }
  };

  const applyImport = (file: PipelineFile) => {
    if (!workspace) return;
    try {
      // Restores the previous blocks and rethrows if the file cannot be loaded
      loadWorkspaceState(workspace, file.workspace);
    } catch (err) {
      const reason = err instanceof Error ? err.message : String(err);
      setImportError(`Could not load "${file.name}": ${reason}`);
      return;
    }
    // The imported blocks are not a version of the open server pipeline, same as New
    setCurrentPipeline(null, null, null);
    clearShareContext();
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const input = e.target;
    const selected = input.files?.[0];
    // Clear the input so picking the same file again fires another change event
    input.value = "";
    if (!selected || !workspace) return;

    setImportError(null);
    let file: PipelineFile;
    try {
      file = parsePipelineFile(await readFileText(selected));
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "Could not read the selected file.");
      return;
    }

    if (workspace.getAllBlocks(false).length > 0) {
      setPendingImport(file);
      return;
    }
    applyImport(file);
  };

  const confirmImport = () => {
    if (pendingImport) applyImport(pendingImport);
    setPendingImport(null);
  };

  const handleUndo = () => {
    if (!isReadOnly) workspace?.undo(false);
  };
  const handleRedo = () => {
    if (!isReadOnly) workspace?.undo(true);
  };

  // Shift+? opens the shortcuts modal
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (showSaveModal) return;
      if (e.key === "?" && e.shiftKey && !e.ctrlKey && !e.metaKey) {
        const target = e.target as HTMLElement;
        const isEditable =
          target instanceof HTMLInputElement ||
          target instanceof HTMLTextAreaElement ||
          target instanceof HTMLSelectElement ||
          target.isContentEditable;
        if (isEditable) return;
        e.preventDefault();
        setShowShortcutsModal(true);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [showSaveModal]);

  const { selectedIds: multiSelectedIds, clearSelection: clearMultiSelect } = useMultiSelect(
    workspace,
    { enabled: selectionPhase === "idle" && !isReadOnly, readOnly: isReadOnly },
  );

  // Register global keyboard shortcuts
  useKeyboardShortcuts({
    onRun: handleRun,
    onDownload: handleDownload,
    onUndo: handleUndo,
    onRedo: handleRedo,
    workspace,
    disabled: showSaveModal,
    multiSelectedIds,
    onClearMultiSelect: clearMultiSelect,
  });

  const iconBtn =
    "p-1.5 shrink-0 rounded cursor-pointer hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-600 dark:text-gray-300 disabled:opacity-40 disabled:cursor-not-allowed transition-colors";

  // Determine which blocks feed the Create Macro modal
  const macroSourceBlocks = rangeBlocks.length >= 2 ? rangeBlocks : selectedBlocks;
  const canCreateMacro = macroSourceBlocks.length >= 2 && !isReadOnly;

  // Phase-specific banner labels
  const phaseBannerText =
    selectionPhase === "selecting"
      ? "Click the START block on the canvas…"
      : selectionPhase === "waitingForEnd"
        ? "Now click the END block…"
        : null;

  const bannerError = importError ?? rangeError;

  return (
    <>
      {/* Selection mode / error banner */}
      {(selectionPhase !== "idle" || bannerError) && (
        <div
          role={bannerError ? "alert" : undefined}
          className={`px-4 py-1 text-xs flex items-center gap-2 border-b ${
            bannerError
              ? "bg-red-50 dark:bg-red-950/20 border-red-200 dark:border-red-900/50 text-red-600 dark:text-red-400"
              : "bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900/40 text-amber-700 dark:text-amber-300"
          }`}
        >
          <MousePointer2 size={12} className="shrink-0" />
          <span className="flex-1">{bannerError ?? phaseBannerText}</span>
          {bannerError && (
            <button
              type="button"
              onClick={() => {
                setImportError(null);
                setRangeError(null);
              }}
              className="ml-auto p-0.5 rounded hover:bg-red-100 dark:hover:bg-red-900/40"
              title="Dismiss"
              aria-label="Dismiss error"
            >
              <X size={11} />
            </button>
          )}
        </div>
      )}
      <div className="h-12 flex items-center justify-between gap-2 px-3 bg-slate-100/90 dark:bg-slate-950 border-b border-slate-200 dark:border-slate-800/80 flex-shrink-0">
        <input
          ref={importInputRef}
          type="file"
          accept=".json,application/json"
          onChange={handleImportFile}
          className="hidden"
          aria-label="Import pipeline file"
        />

        <div ref={menuContainerRef} className="flex items-center gap-2 min-w-0">
          {/* File Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === "file" ? null : "file"))}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 shadow-2xs cursor-pointer transition-colors whitespace-nowrap shrink-0"
              aria-haspopup="menu"
              aria-expanded={openMenu === "file"}
            >
              <FolderOpen size={14} className="text-indigo-500" />
              <span>File</span>
              {workspaceDirty && <span className="w-1.5 h-1.5 bg-indigo-500 rounded-full" />}
              <ChevronDown size={13} className="text-slate-400" />
            </button>
            {openMenu === "file" && (
              <div
                role="menu"
                aria-label="File menu"
                className="absolute left-0 top-full mt-1.5 w-56 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl py-1.5 z-50 text-xs"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    handleNew();
                  }}
                  disabled={isReadOnly}
                  title="New"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <FilePlus size={14} className="text-slate-400" />
                  <span>New Workspace</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowSaveModal(true);
                  }}
                  disabled={!workspace || isReadOnly}
                  title="Save Pipeline"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <Save size={14} className="text-slate-400" />
                  <span>Save Pipeline</span>
                  {workspaceDirty && (
                    <span className="ml-auto text-[10px] font-semibold text-indigo-500">
                      Unsaved
                    </span>
                  )}
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowLoadModal(true);
                  }}
                  disabled={!workspace || isReadOnly}
                  title="Load Pipeline"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <FolderOpen size={14} className="text-slate-400" />
                  <span>Open Saved Pipeline</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    importInputRef.current?.click();
                  }}
                  disabled={!workspace || isReadOnly}
                  title="Import Pipeline (.json)"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <FileUp size={14} className="text-slate-400" />
                  <span>Import JSON</span>
                </button>
                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowVersionModal(true);
                  }}
                  disabled={!currentPipelineId || isReadOnly}
                  title="Version History"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <History size={14} className="text-slate-400" />
                  <span>Version History</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowExecutionHistoryModal(true);
                  }}
                  title="Execution History"
                  aria-label="Execution History"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 cursor-pointer"
                >
                  <Clock size={14} className="text-slate-400" />
                  <span>Execution History</span>
                </button>
              </div>
            )}
          </div>

          {/* Tools Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === "tools" ? null : "tools"))}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 shadow-2xs cursor-pointer transition-colors whitespace-nowrap shrink-0"
              aria-haspopup="menu"
              aria-expanded={openMenu === "tools"}
            >
              <Wrench size={14} className="text-violet-500" />
              <span>Tools</span>
              <ChevronDown size={13} className="text-slate-400" />
            </button>
            {openMenu === "tools" && (
              <div
                role="menu"
                aria-label="Tools menu"
                className="absolute left-0 top-full mt-1.5 w-60 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl py-1.5 z-50 text-xs"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowBatchModal(true);
                  }}
                  disabled={isExecuting || blockCount === 0 || isReadOnly}
                  title="Batch Run"
                  aria-label="Batch Run"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <Layers size={14} className="text-indigo-500" />
                  <div>
                    <div className="font-medium">Batch Run</div>
                    <div className="text-[10px] text-slate-400">Process multiple photos/videos</div>
                  </div>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowSweepModal(true);
                  }}
                  disabled={isExecuting || blockCount === 0 || isReadOnly || !originalImage}
                  title="Compare Variants"
                  aria-label="Compare Variants"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <Grid3x3 size={14} className="text-indigo-500" />
                  <div>
                    <div className="font-medium">Compare Variants</div>
                    <div className="text-[10px] text-slate-400">Sweep block settings in a grid</div>
                  </div>
                </button>
                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
                <button
                  type="button"
                  role="menuitem"
                  id="btn-select-macro-range"
                  onClick={() => {
                    setOpenMenu(null);
                    if (selectionPhase === "idle") {
                      setRangeBlocks([]);
                      setRangeError(null);
                      setSelectionPhase("selecting");
                    } else {
                      resetSelectionState();
                    }
                  }}
                  disabled={isReadOnly || (selectionPhase === "idle" && blockCount === 0)}
                  title="2-click range selection: click start block then end block"
                  aria-label={selectionPhase === "idle" ? "Select Range" : "Cancel Selection"}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <MousePointer2 size={14} className="text-violet-500" />
                  <span>
                    {selectionPhase === "idle" ? "Select Range for Macro" : "Cancel Selection"}
                  </span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  id="btn-create-macro"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowCreateMacroModal(true);
                  }}
                  disabled={!canCreateMacro}
                  title={
                    rangeBlocks.length >= 2
                      ? `Create macro from ${rangeBlocks.length} selected blocks`
                      : "Create Macro from selected workspace blocks"
                  }
                  aria-label="Create Macro"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <FolderPlus size={14} className="text-emerald-500" />
                  <span>Create Macro</span>
                </button>
                <div className="my-1 border-t border-slate-100 dark:border-slate-800" />
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowShareModal(true);
                  }}
                  disabled={!workspace || isReadOnly}
                  title="Share Pipeline"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <Share2 size={14} className="text-slate-400" />
                  <span>Share Pipeline</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    setShowShortcutsModal(true);
                  }}
                  title="Keyboard Shortcuts (⇧?)"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 cursor-pointer"
                >
                  <Keyboard size={14} className="text-slate-400" />
                  <span>Keyboard Shortcuts</span>
                </button>
              </div>
            )}
          </div>

          {/* Export Menu */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setOpenMenu((m) => (m === "export" ? null : "export"))}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 shadow-2xs cursor-pointer transition-colors whitespace-nowrap shrink-0"
              aria-haspopup="menu"
              aria-expanded={openMenu === "export"}
            >
              <Download size={14} className="text-emerald-500" />
              <span>Export</span>
              <ChevronDown size={13} className="text-slate-400" />
            </button>
            {openMenu === "export" && (
              <div
                role="menu"
                aria-label="Export menu"
                className="absolute left-0 top-full mt-1.5 w-60 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl py-1.5 z-50 text-xs"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    handleDownload();
                  }}
                  disabled={!processedImage}
                  title={`Download (${mod}S)`}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <Download size={14} className="text-emerald-500" />
                  <span className="flex-1">Download Image</span>
                  <span className="text-[10px] text-slate-400 font-mono">{mod}S</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    void handleExportPython();
                  }}
                  disabled={!workspace || isReadOnly || isExportingPython}
                  title="Export as Python Script (.py)"
                  aria-label="Export as Python Script (.py)"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  {isExportingPython ? (
                    <Loader2 size={14} className="animate-spin text-indigo-500" />
                  ) : (
                    <FileCode size={14} className="text-indigo-500" />
                  )}
                  <span>Export Python Script (.py)</span>
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpenMenu(null);
                    handleExport();
                  }}
                  disabled={!workspace || isReadOnly}
                  title="Export Pipeline (.json)"
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-left text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-40 cursor-pointer"
                >
                  <FileDown size={14} className="text-slate-400" />
                  <span>Export Pipeline (.json)</span>
                </button>
              </div>
            )}
          </div>

          <div className="flex items-center gap-0.5 rounded-lg border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 p-0.5 shadow-2xs shrink-0">
            <button
              onClick={handleUndo}
              disabled={isReadOnly}
              className={iconBtn}
              title={`Undo (${mod}Z)`}
            >
              <Undo2 size={15} />
            </button>
            <button
              onClick={handleRedo}
              disabled={isReadOnly}
              className={iconBtn}
              title={`Redo (${mod}Y or ${mod}⇧Z)`}
            >
              <Redo2 size={15} />
            </button>
          </div>

          {currentPipelineId && (
            <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 shrink-0 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-2xs">
              <span className="text-[11px] font-semibold text-slate-700 dark:text-slate-200 truncate max-w-[140px]">
                {currentPipelineName}
              </span>
              <span className="text-[9px] px-1.5 py-0.5 rounded-full font-extrabold bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300">
                v{currentVersionNumber}
              </span>
              {workspaceDirty && (
                <span className="w-1.5 h-1.5 rounded-full bg-orange-500" title="Unsaved changes" />
              )}
            </div>
          )}

          {selectionPhase !== "idle" && (
            <button
              id="btn-cancel-macro-selection"
              onClick={resetSelectionState}
              className="flex items-center gap-1.5 shrink-0 whitespace-nowrap px-3 py-1 rounded-md text-xs font-medium text-orange-600 dark:text-orange-400 border border-orange-300 dark:border-orange-700 bg-orange-50 dark:bg-orange-950/30 animate-pulse cursor-pointer"
              title="Cancel range selection"
              aria-label="Cancel Selection"
            >
              <X size={14} />
              <span>Cancel Selection</span>
            </button>
          )}
        </div>

        {/* Primary CTA + Stats */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={handleRun}
            disabled={isExecuting || !originalImage}
            className="flex items-center gap-1.5 shrink-0 whitespace-nowrap px-4 py-1.5 rounded-lg cursor-pointer text-xs font-semibold text-white bg-gradient-to-r from-indigo-600 to-violet-600 hover:brightness-110 shadow-sm shadow-indigo-500/20 disabled:opacity-45 disabled:shadow-none disabled:cursor-not-allowed transition-all"
            title={`Run Pipeline (${mod}Enter)`}
          >
            {isExecuting ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
            <span>{isExecuting ? "Running..." : "Run"}</span>
          </button>

          {/* Live Statistics Display */}
          {blockCount > 0 && (
            <div className="relative group cursor-help pl-2.5 flex items-center shrink-0 border-l border-slate-200 dark:border-slate-700 ml-1">
              <div className="flex items-center gap-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-2.5 py-1 whitespace-nowrap">
                <span className="font-semibold text-xs text-slate-700 dark:text-slate-200">
                  {blockCount} {blockCount === 1 ? "block" : "blocks"}
                </span>
                <span
                  className={`inline-flex items-center rounded-full px-1.5 py-0.5 text-[10px] uppercase font-bold tracking-wide ${
                    complexity === "High"
                      ? "bg-red-50 text-red-600 dark:bg-red-950/50 dark:text-red-400"
                      : complexity === "Medium"
                        ? "bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400"
                        : "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400"
                  }`}
                >
                  {complexity} Complexity
                </span>
              </div>

              <div className="absolute right-0 top-full mt-2 w-56 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-lg shadow-xl p-3 z-50 opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity duration-200">
                <div className="font-semibold text-xs text-gray-800 dark:text-gray-200 mb-2 border-b border-gray-100 dark:border-gray-700 pb-1.5 uppercase tracking-wider">
                  Block Breakdown
                </div>
                <div className="space-y-1.5">
                  {Object.entries(categoryCounts)
                    .sort((a, b) => b[1] - a[1])
                    .map(([cat, count]) => (
                      <div
                        key={cat}
                        className="flex justify-between items-center text-xs text-gray-600 dark:text-gray-300"
                      >
                        <span className="truncate pr-2">{cat}</span>
                        <span className="font-medium bg-gray-100 dark:bg-gray-700 px-1.5 py-0.5 rounded text-[10px]">
                          {count}
                        </span>
                      </div>
                    ))}
                </div>
                <div className="mt-2.5 pt-2 border-t border-gray-100 dark:border-gray-700 flex justify-between items-center text-gray-500 dark:text-gray-400 text-[10px] uppercase">
                  <span>Unique Types</span>
                  <span className="font-bold text-gray-700 dark:text-gray-200 bg-gray-100 dark:bg-gray-700 px-1.5 py-0.5 rounded">
                    {uniqueBlockTypes}
                  </span>
                </div>
                <div className="mt-1.5 flex justify-between items-center text-gray-500 dark:text-gray-400 text-[10px] uppercase">
                  <span>Pipeline Steps</span>
                  <span className="font-bold text-gray-700 dark:text-gray-200 bg-gray-100 dark:bg-gray-700 px-1.5 py-0.5 rounded">
                    {pipelineStepCount ?? "—"}
                  </span>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {showShareModal && (
        <SharePipelineModal
          workspace={workspace}
          onClose={() => setShowShareModal(false)}
          onSaveFirst={() => setShowSaveModal(true)}
        />
      )}

      {showShortcutsModal && (
        <KeyboardShortcutsModal onClose={() => setShowShortcutsModal(false)} />
      )}

      {showSaveModal && (
        <SavePipelineModal workspace={workspace} onClose={() => setShowSaveModal(false)} />
      )}

      {showLoadModal && (
        <LoadPipelineModal workspace={workspace} onClose={() => setShowLoadModal(false)} />
      )}

      {showVersionModal && (
        <VersionHistoryModal workspace={workspace} onClose={() => setShowVersionModal(false)} />
      )}
      {showExecutionHistoryModal && (
        <ExecutionHistoryModal onClose={() => setShowExecutionHistoryModal(false)} />
      )}

      {showBatchModal && workspace && (
        <BatchProcessingModal
          graph={extractExecutableGraph(workspace)}
          onClose={() => setShowBatchModal(false)}
        />
      )}

      {showSweepModal && workspace && (
        <ParameterSweepModal
          workspace={workspace}
          onClose={() => setShowSweepModal(false)}
          onApplied={handleRun}
        />
      )}

      {showCreateMacroModal && (
        <CreateMacroModal
          selectedBlocks={macroSourceBlocks}
          onClose={() => {
            setShowCreateMacroModal(false);
            // Clear range blocks after modal closes so the button goes back to disabled
            setRangeBlocks([]);
          }}
        />
      )}

      <ValidationWarningModal {...validationModalProps} />

      <ConfirmDialog
        isOpen={showNewWorkspaceConfirm}
        title="Clear Workspace"
        message="This will clear all blocks and the uploaded image. Continue?"
        confirmLabel="Clear"
        cancelLabel="Cancel"
        onConfirm={confirmNewWorkspace}
        onCancel={() => setShowNewWorkspaceConfirm(false)}
      />

      <ConfirmDialog
        isOpen={pendingImport !== null}
        title="Import Pipeline"
        message={`Importing "${pendingImport?.name ?? ""}" will replace the blocks in the workspace. Continue?`}
        confirmLabel="Replace"
        cancelLabel="Cancel"
        onConfirm={confirmImport}
        onCancel={() => setPendingImport(null)}
      />
    </>
  );
}
