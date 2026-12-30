import { useState, useEffect } from "react";
import * as Blockly from "blockly";
import { Check, FolderOpen, Loader2, Pencil, Search, Trash2, X } from "lucide-react";
import { usePipelineStore } from "../store/pipelineStore";
import {
  deletePipeline,
  getPipelineLatest,
  listPipelines,
  renamePipeline,
} from "../api/persistence";
import type { Pipeline } from "../api/persistence";
import { migrateWorkspaceJson } from "../utils/workspaceMigrations";
import ConfirmDialog from "./ConfirmDialog";

interface LoadPipelineModalProps {
  workspace: Blockly.WorkspaceSvg | null;
  onClose: () => void;
}

export default function LoadPipelineModal({ workspace, onClose }: LoadPipelineModalProps) {
  const {
    setCurrentPipeline,
    setShareEditContext,
    clearShareContext,
    setWorkspaceDirty,
    currentPipelineId,
    currentVersionNumber,
    shareToken,
    sharedVersionNumber,
  } = usePipelineStore();
  const [pipelines, setPipelines] = useState<Pipeline[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [actionId, setActionId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingName, setEditingName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [showLoadConfirm, setShowLoadConfirm] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [pendingPipeline, setPendingPipeline] = useState<Pipeline | null>(null);
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null);

  const fetchPipelines = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await listPipelines();
      setPipelines(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load pipelines list");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void fetchPipelines();
  }, []);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (editingId !== null) {
        setEditingId(null);
        setEditingName("");
        setError(null);
        return;
      }
      onClose();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onClose, editingId]);

  const handleLoad = async (pipeline: Pipeline) => {
    if (!workspace) return;

    const existingBlocks = workspace.getAllBlocks(false);
    if (existingBlocks.length > 0) {
      setPendingPipeline(pipeline);
      setShowLoadConfirm(true);
      return;
    }

    await performLoad(pipeline);
  };

  const performLoad = async (pipeline: Pipeline) => {
    if (!workspace) return;

    setActionId(pipeline.id);
    setError(null);

    try {
      const latestVersion = await getPipelineLatest(pipeline.id);

      // Load workspace state into Blockly
      const snapshot = Blockly.serialization.workspaces.save(workspace);
      workspace.clear();

      try {
        Blockly.serialization.workspaces.load(
          migrateWorkspaceJson(latestVersion.workspace_json),
          workspace,
        );
      } catch (loadErr) {
        // Fallback to snapshot in case of load failure
        Blockly.serialization.workspaces.load(snapshot, workspace);
        throw loadErr;
      }

      // Reset read-image file label to "No image" if present
      workspace.getBlocksByType("basic_readimage", false).forEach((block) => {
        block.getField("filename_label")?.setValue("No image");
      });

      setCurrentPipeline(pipeline.id, pipeline.name, latestVersion.version_number);
      clearShareContext();
      setWorkspaceDirty(false);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load the pipeline configuration");
    } finally {
      setActionId(null);
    }
  };

  const confirmLoad = async () => {
    setShowLoadConfirm(false);
    if (pendingPipeline) {
      await performLoad(pendingPipeline);
      setPendingPipeline(null);
    }
  };

  const handleDelete = async (pipelineId: string) => {
    setPendingDeleteId(pipelineId);
    setShowDeleteConfirm(true);
  };

  const confirmDelete = async () => {
    setShowDeleteConfirm(false);
    if (!pendingDeleteId) return;

    setActionId(pendingDeleteId);
    setError(null);

    try {
      await deletePipeline(pendingDeleteId);
      setPipelines((prev) => prev.filter((p) => p.id !== pendingDeleteId));
      if (currentPipelineId === pendingDeleteId) {
        setCurrentPipeline(null, null, null);
        clearShareContext();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete pipeline");
    } finally {
      setActionId(null);
      setPendingDeleteId(null);
    }
  };

  const handleStartRename = (pipeline: Pipeline) => {
    setEditingId(pipeline.id);
    setEditingName(pipeline.name);
    setError(null);
  };

  const handleCancelRename = () => {
    setEditingId(null);
    setEditingName("");
    setError(null);
  };

  const handleSaveRename = async (pipeline: Pipeline) => {
    const trimmed = editingName.trim();
    if (!trimmed) {
      setError("Pipeline name cannot be empty.");
      return;
    }
    if (trimmed === pipeline.name) {
      handleCancelRename();
      return;
    }

    setActionId(pipeline.id);
    setError(null);

    try {
      const updated = await renamePipeline(pipeline.id, trimmed);
      setPipelines((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      if (currentPipelineId === updated.id && currentVersionNumber !== null) {
        if (shareToken && sharedVersionNumber !== null) {
          setShareEditContext(updated.id, updated.name, currentVersionNumber, shareToken);
        } else {
          setCurrentPipeline(updated.id, updated.name, currentVersionNumber);
        }
      }
      setEditingId(null);
      setEditingName("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rename pipeline");
    } finally {
      setActionId(null);
    }
  };

  const filteredPipelines = pipelines.filter((p) =>
    p.name.toLowerCase().includes(searchQuery.toLowerCase()),
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-xs"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Load Pipeline"
        className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-full max-w-lg mx-4 overflow-hidden border border-gray-200 dark:border-gray-700 flex flex-col max-h-[80vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50 flex-shrink-0">
          <div className="flex items-center gap-2">
            <FolderOpen size={18} className="text-indigo-500" />
            <h2 className="text-sm font-semibold text-gray-800 dark:text-gray-100">
              Load Pipeline
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition-colors"
            title="Close"
            aria-label="Close"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 flex-1 overflow-y-auto space-y-4 min-h-0">
          {error && (
            <div className="p-3 text-xs bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-900/50 text-red-600 dark:text-red-400 rounded-lg">
              {error}
            </div>
          )}

          {/* Search bar */}
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search pipelines..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-xs bg-gray-50 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg text-gray-700 dark:text-gray-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
            />
          </div>

          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-12 text-gray-400 dark:text-gray-500">
              <Loader2 size={24} className="animate-spin text-indigo-500 mb-2" />
              <span className="text-xs">Loading pipelines...</span>
            </div>
          ) : filteredPipelines.length === 0 ? (
            <div className="text-center py-12 text-gray-400 dark:text-gray-500">
              <span className="text-xs">
                {searchQuery ? "No pipelines match your search." : "No saved pipelines found."}
              </span>
            </div>
          ) : (
            <div className="divide-y divide-gray-100 dark:divide-gray-700 border border-gray-100 dark:border-gray-700 rounded-lg overflow-hidden">
              {filteredPipelines.map((pipeline) => {
                const isEditing = editingId === pipeline.id;
                const isBusy = actionId === pipeline.id;
                return (
                  <div
                    key={pipeline.id}
                    className="flex items-center justify-between p-3.5 hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors"
                  >
                    {isEditing ? (
                      <>
                        <div className="min-w-0 flex-1 pr-3">
                          <input
                            type="text"
                            aria-label="Rename pipeline"
                            value={editingName}
                            onChange={(e) => setEditingName(e.target.value)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter") {
                                e.preventDefault();
                                void handleSaveRename(pipeline);
                              } else if (e.key === "Escape") {
                                e.stopPropagation();
                                handleCancelRename();
                              }
                            }}
                            disabled={isBusy}
                            autoFocus
                            className="w-full px-2.5 py-1.5 text-xs bg-white dark:bg-gray-900 border border-indigo-400 dark:border-indigo-500 rounded-lg text-gray-800 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-50"
                          />
                        </div>
                        <div className="flex items-center gap-1.5 flex-shrink-0">
                          <button
                            type="button"
                            onClick={() => void handleSaveRename(pipeline)}
                            disabled={isBusy}
                            className="p-1.5 rounded-lg text-white bg-indigo-500 hover:bg-indigo-600 disabled:opacity-50 transition-colors"
                            title="Save rename"
                            aria-label="Save rename"
                          >
                            {isBusy ? (
                              <Loader2 size={14} className="animate-spin" />
                            ) : (
                              <Check size={14} />
                            )}
                          </button>
                          <button
                            type="button"
                            onClick={handleCancelRename}
                            disabled={isBusy}
                            className="p-1.5 rounded-lg border border-gray-300 dark:border-gray-600 hover:bg-gray-100 dark:hover:bg-gray-600 text-gray-500 dark:text-gray-300 disabled:opacity-50 transition-colors"
                            title="Cancel rename"
                            aria-label="Cancel rename"
                          >
                            <X size={14} />
                          </button>
                        </div>
                      </>
                    ) : (
                      <>
                        <div className="min-w-0 pr-4">
                          <h3 className="text-xs font-semibold text-gray-800 dark:text-gray-100 truncate">
                            {pipeline.name}
                          </h3>
                          <p className="text-[10px] text-gray-400 dark:text-gray-500 mt-1">
                            Last updated: {new Date(pipeline.updated_at).toLocaleDateString()} at{" "}
                            {new Date(pipeline.updated_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </p>
                        </div>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          <button
                            onClick={() => handleLoad(pipeline)}
                            disabled={actionId !== null}
                            className="py-1.5 px-3 rounded-lg text-xs font-medium text-white bg-indigo-500 hover:bg-indigo-600 disabled:opacity-50 transition-colors shadow-xs"
                          >
                            {isBusy ? <Loader2 size={12} className="animate-spin" /> : "Load"}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleStartRename(pipeline)}
                            disabled={actionId !== null}
                            className="p-1.5 rounded-lg border border-gray-300 dark:border-gray-600 hover:bg-indigo-50 dark:hover:bg-indigo-950/30 text-gray-400 hover:text-indigo-600 dark:hover:text-indigo-400 disabled:opacity-50 transition-colors"
                            title="Rename pipeline"
                            aria-label="Rename pipeline"
                          >
                            <Pencil size={14} />
                          </button>
                          <button
                            onClick={() => handleDelete(pipeline.id)}
                            disabled={actionId !== null}
                            className="p-1.5 rounded-lg border border-gray-300 dark:border-gray-600 hover:bg-red-50 dark:hover:bg-red-950/20 text-gray-400 hover:text-red-500 dark:hover:text-red-400 disabled:opacity-50 transition-colors"
                            title="Delete pipeline"
                          >
                            <Trash2 size={14} />
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      <ConfirmDialog
        isOpen={showLoadConfirm}
        title="Replace Workspace"
        message="Loading a pipeline will replace your current workspace. Continue?"
        confirmLabel="Load"
        cancelLabel="Cancel"
        onConfirm={confirmLoad}
        onCancel={() => {
          setShowLoadConfirm(false);
          setPendingPipeline(null);
        }}
      />

      <ConfirmDialog
        isOpen={showDeleteConfirm}
        title="Delete Pipeline"
        message="Are you sure you want to delete this pipeline and all its version history?"
        confirmLabel="Delete"
        cancelLabel="Cancel"
        variant="destructive"
        onConfirm={confirmDelete}
        onCancel={() => {
          setShowDeleteConfirm(false);
          setPendingDeleteId(null);
        }}
      />
    </div>
  );
}
