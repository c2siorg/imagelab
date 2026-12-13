import { useState } from "react";
import type * as Blockly from "blockly";
import { executePipeline, PipelineApiError } from "../api/pipeline";
import { usePipelineStore } from "../store/pipelineStore";
import { validatePipelineGraph, type ValidationWarning } from "../utils/validatePipelineGraph";
import { extractExecutableGraph } from "./usePipeline";
import { useStepInspection } from "./useStepInspection";

type ExecutableGraph = ReturnType<typeof extractExecutableGraph>;

// Shared across all hook mounts (Toolbar, StepResultsPane) so any new run
// aborts any previous in-flight run and discards stale responses.
let activeAbortController: AbortController | null = null;
let executionSeq = 0;

/**
 * Runs the workspace pipeline: extracts the graph, validates it (pausing for the
 * user's confirmation on warnings) and executes it. Spread `validationModalProps`
 * onto a `ValidationWarningModal`.
 */
export function usePipelineRun(workspace: Blockly.WorkspaceSvg | null) {
  const inspectStep = useStepInspection();
  const [showWarnings, setShowWarnings] = useState(false);
  const [warnings, setWarnings] = useState<ValidationWarning[]>([]);
  const [pendingGraph, setPendingGraph] = useState<ExecutableGraph | null>(null);

  const executeGraph = async (graph: ExecutableGraph) => {
    const store = usePipelineStore.getState();
    const { originalImage, imageFormat, setActiveStep, setError, setExecuting, setTiming } = store;
    if (!originalImage) return;

    activeAbortController?.abort();
    const controller = new AbortController();
    activeAbortController = controller;
    const seq = ++executionSeq;

    setExecuting(true);
    store.setPipelineStepCount(graph.nodes.length);
    setError(null);
    setTiming(null);
    store.setExecutionId(null);
    store.setStepResults([]);
    setActiveStep(null);
    store.setActiveStepImage(null);
    store.setActiveStepAnalysis(null);
    store.setActiveStepHistogram(null);

    try {
      const response = await executePipeline(
        {
          image: originalImage,
          image_format: imageFormat,
          graph,
        },
        controller.signal,
      );

      if (seq !== executionSeq) return;

      setTiming(response.timings ?? null);
      store.setExecutionId(response.execution_id ?? null);
      store.setStepResults(response.step_results ?? []);

      const lastStep = response.step_results?.filter((step) => step.success).at(-1);
      if (response.success && response.image) {
        store.setProcessedImage(response.image);
        if (lastStep) {
          await inspectStep(lastStep, { clearAnalysis: false });
        } else {
          setActiveStep(null);
        }
        store.setWorkspaceDirty(false);
      } else {
        setError(response.error || "Pipeline execution failed", response.step);
        if (lastStep) {
          await inspectStep(lastStep, { clearAnalysis: false });
        }
      }
    } catch (err) {
      if ((err instanceof DOMException && err.name === "AbortError") || seq !== executionSeq) {
        return;
      }
      if (err instanceof PipelineApiError) {
        setError(`Step execution failed in ${err.detail.step_type}: ${err.detail.message}`);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Network error");
      }
      setTiming(null);
    } finally {
      if (seq === executionSeq) {
        setExecuting(false);
      }
    }
  };

  const run = async () => {
    if (!workspace || !usePipelineStore.getState().originalImage) return;

    const graph = extractExecutableGraph(workspace);
    if (graph.nodes.length === 0) {
      usePipelineStore
        .getState()
        .setError('No pipeline found. Add a "Read Image" block and connect operations.');
      return;
    }

    const validationResult = validatePipelineGraph(graph, 3);
    if (!validationResult.valid && validationResult.warnings.length > 0) {
      setPendingGraph(graph);
      setWarnings(validationResult.warnings);
      setShowWarnings(true);
      return;
    }

    setPendingGraph(null);
    await executeGraph(graph);
  };

  const runAnyway = () => {
    setShowWarnings(false);
    const graph = pendingGraph || (workspace ? extractExecutableGraph(workspace) : null);
    setPendingGraph(null);
    if (graph) void executeGraph(graph);
  };

  const cancel = () => {
    setShowWarnings(false);
    setWarnings([]);
    setPendingGraph(null);
  };

  return {
    run,
    validationModalProps: {
      isOpen: showWarnings,
      warnings,
      onRunAnyway: runAnyway,
      onCancel: cancel,
    },
  };
}
