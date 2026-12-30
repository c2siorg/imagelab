import { useEffect, useState } from "react";
import type * as Blockly from "blockly";
import { Lightbulb, X } from "lucide-react";
import { categories } from "../blocks/categories";
import { EXAMPLE_PIPELINES, exampleWorkspace } from "../data/examplePipelines";
import type { ExamplePipeline } from "../data/examplePipelines";
import { usePipelineStore } from "../store/pipelineStore";
import { loadWorkspaceState } from "../utils/workspaceLoad";
import ConfirmDialog from "./ConfirmDialog";

const BLOCK_LABELS = new Map(
  categories.flatMap((category) => category.blocks.map((block) => [block.type, block.label])),
);

interface ExamplesModalProps {
  workspace: Blockly.WorkspaceSvg | null;
  onClose: () => void;
}

/** Ready-made pipelines a user can load into the workspace with one click. */
export default function ExamplesModal({ workspace, onClose }: ExamplesModalProps) {
  const { setCurrentPipeline, clearShareContext } = usePipelineStore();
  const [pending, setPending] = useState<ExamplePipeline | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !pending) onClose();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onClose, pending]);

  const apply = (example: ExamplePipeline) => {
    if (!workspace) return;
    try {
      // Restores the previous blocks and rethrows if the example cannot be loaded
      loadWorkspaceState(workspace, exampleWorkspace(example));
    } catch (err) {
      const reason = err instanceof Error ? err.message : String(err);
      setError(`Could not load "${example.title}": ${reason}`);
      return;
    }
    // An example is a new, unsaved pipeline, same as importing a file
    setCurrentPipeline(null, null, null);
    clearShareContext();
    onClose();
  };

  const choose = (example: ExamplePipeline) => {
    setError(null);
    if (workspace && workspace.getAllBlocks(false).length > 0) {
      setPending(example);
      return;
    }
    apply(example);
  };

  return (
    <>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-xs"
        onClick={onClose}
        role="presentation"
      >
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Examples"
          className="bg-white dark:bg-gray-800 rounded-xl shadow-2xl w-full max-w-3xl mx-4 overflow-hidden border border-gray-200 dark:border-gray-700 flex flex-col max-h-[85vh]"
          onClick={(e) => e.stopPropagation()}
        >
          <div className="flex items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50 flex-shrink-0">
            <div className="flex items-center gap-2">
              <Lightbulb size={18} className="text-indigo-500" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-gray-800 dark:text-gray-100">Examples</h2>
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

          <div className="p-5 flex-1 overflow-y-auto space-y-4 min-h-0">
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Pick a ready-made pipeline to load into the workspace, then run it on your image and
              change its settings to see what each block does.
            </p>

            {error && (
              <div
                role="alert"
                className="p-3 text-xs bg-red-50 dark:bg-red-950/20 border border-red-200 dark:border-red-900/50 text-red-600 dark:text-red-400 rounded-lg"
              >
                {error}
              </div>
            )}

            <ul className="grid gap-3 sm:grid-cols-2">
              {EXAMPLE_PIPELINES.map((example) => (
                <li
                  key={example.id}
                  className="flex flex-col gap-2 p-4 rounded-lg border border-gray-200 dark:border-gray-700 hover:border-indigo-300 dark:hover:border-indigo-700 transition-colors"
                >
                  <h3 className="text-sm font-semibold text-gray-800 dark:text-gray-100">
                    {example.title}
                  </h3>
                  <p className="text-xs text-gray-600 dark:text-gray-300 flex-1">
                    {example.description}
                  </p>
                  <ol
                    aria-label={`Blocks in ${example.title}`}
                    className="flex flex-wrap gap-1 text-[11px]"
                  >
                    {example.steps.map((step, i) => (
                      <li
                        key={i}
                        className="px-1.5 py-0.5 rounded bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300"
                      >
                        {BLOCK_LABELS.get(step.type) ?? step.type}
                      </li>
                    ))}
                  </ol>
                  <button
                    type="button"
                    onClick={() => choose(example)}
                    disabled={!workspace}
                    aria-label={`Use ${example.title}`}
                    className="self-start mt-1 px-3 py-1.5 rounded-lg text-xs font-semibold text-indigo-700 dark:text-indigo-300 bg-white dark:bg-slate-900 border border-indigo-200/80 dark:border-indigo-800/70 hover:bg-indigo-50 dark:hover:bg-indigo-950/40 disabled:opacity-50 disabled:cursor-not-allowed transition-colors cursor-pointer"
                  >
                    Use example
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {/* Beside the overlay, not inside it, so a click on the dialog's backdrop doesn't close Examples */}
      <ConfirmDialog
        isOpen={pending !== null}
        title="Load Example"
        message={`Loading "${pending?.title ?? ""}" will replace the blocks in the workspace. Continue?`}
        confirmLabel="Replace"
        cancelLabel="Cancel"
        onConfirm={() => {
          const example = pending;
          setPending(null);
          if (example) apply(example);
        }}
        onCancel={() => setPending(null)}
      />
    </>
  );
}
