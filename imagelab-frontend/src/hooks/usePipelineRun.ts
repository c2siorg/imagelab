import { useState } from "react";
import type * as Blockly from "blockly";
import { executePipeline, PipelineApiError } from "../api/pipeline";
import { usePipelineStore } from "../store/pipelineStore";
import { validatePipelineGraph, type ValidationWarning } from "../utils/validatePipelineGraph";
import {
  clearActiveAbortController,
  getCurrentExecutionSeq,
  startPipelineRun,
} from "../utils/pipelineCancellation";
import { extractExecutableGraph } from "./usePipeline";
import { useStepInspection } from "./useStepInspection";

type ExecutableGraph = ReturnType<typeof extractExecutableGraph>;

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
    const {
      originalImage,
      imageFormat,
      secondImage,
      setActiveStep,
      setError,
      setExecuting,
      setTiming,
    } = store;
    if (!originalImage) return;

    const { controller, seq } = startPipelineRun();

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
          ...(secondImage ? { second_image: secondImage } : {}),
          graph,
        },
        controller.signal,
      );

      if (seq !== getCurrentExecutionSeq()) return;

      setTiming(response.timings ?? null);
      store.setExecutionId(response.execution_id ?? null);
      store.setStepResults(response.step_results ?? []);

      const lastStep = response.step_results?.filter((step) => step.success).at(-1);
      if (response.success && response.image) {
        store.setProcessedImage(response.image);
        if (lastStep) {
          await inspectStep(lastStep, { clearAnalysis: false });
          if (seq !== getCurrentExecutionSeq()) return;
        } else {
          setActiveStep(null);
        }
        store.setWorkspaceDirty(false);
      } else {
        setError(response.error || "Pipeline execution failed", response.step);
        if (lastStep) {
          await inspectStep(lastStep, { clearAnalysis: false });
          if (seq !== getCurrentExecutionSeq()) return;
        }
      }
    } catch (err) {
      if (
        (err instanceof DOMException && err.name === "AbortError") ||
        seq !== getCurrentExecutionSeq()
      ) {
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
      clearActiveAbortController(controller);
      if (seq === getCurrentExecutionSeq()) {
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
