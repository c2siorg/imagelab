import { useEffect, useState } from "react";
import { BarChart3, Loader2 } from "lucide-react";
import { fetchQualityMetrics, type QualityMetricsResponse } from "../api/pipeline";
import { usePipelineStore } from "../store/pipelineStore";
import HistogramCanvas from "./HistogramCanvas";
import StatsGrid from "./StatsGrid";

function EmptyState({ message }: { message: string }) {
  return (
    <div className="h-full flex items-center justify-center text-xs text-gray-400 dark:text-gray-500 bg-white dark:bg-gray-800">
      {message}
    </div>
  );
}

export default function ImageAnalysisPanel() {
  const {
    originalImage,
    stepResults,
    activeStepBlockId,
    activeStepIndex,
    activeStepImage,
    activeStepAnalysis,
    activeStepHistogram,
    isInspectingStep,
    workspaceDirty,
  } = usePipelineStore();

  const [metricsState, setMetricsState] = useState<{
    key: string;
    data: QualityMetricsResponse;
  } | null>(null);

  const pairKey =
    originalImage && activeStepImage
      ? `${originalImage.length}:${originalImage.slice(0, 24)}:${activeStepImage.length}:${activeStepImage.slice(0, 24)}`
      : null;

  useEffect(() => {
    if (!originalImage || !activeStepImage || !pairKey) {
      return;
    }
    let cancelled = false;
    const controller = new AbortController();
    fetchQualityMetrics(originalImage, activeStepImage, controller.signal)
      .then((res) => {
        if (!cancelled && !controller.signal.aborted) {
          setMetricsState({ key: pairKey, data: res });
        }
      })
      .catch(() => {
        if (!cancelled && !controller.signal.aborted) {
          setMetricsState(null);
        }
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [originalImage, activeStepImage, pairKey]);

  const metrics = pairKey && metricsState?.key === pairKey ? metricsState.data : null;

  if (stepResults.length === 0) {
    return <EmptyState message="Run the pipeline to inspect image analysis" />;
  }

  if (!activeStepBlockId && activeStepIndex === null) {
    return <EmptyState message="Select a step to view its histogram and stats" />;
  }

  if (isInspectingStep && !activeStepAnalysis) {
    return (
      <div className="h-full flex items-center justify-center gap-2 text-xs text-gray-500 dark:text-gray-400 bg-white dark:bg-gray-800">
        <Loader2 size={14} className="animate-spin" />
        Loading step analysis
      </div>
    );
  }

  if (!activeStepAnalysis || !activeStepHistogram || !activeStepImage) {
    return (
      <EmptyState message="Click a step result or matching workspace block to load analysis" />
    );
  }

  const selectedStepLabel =
    activeStepIndex !== null ? `Step ${activeStepIndex}` : (activeStepBlockId ?? "Selected step");

  return (
    <div className="h-full min-h-0 bg-white dark:bg-gray-800 overflow-auto">
      {workspaceDirty && (
        <div className="sticky top-0 z-10 border-b border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-900/30 px-3 py-1.5 text-xs text-amber-700 dark:text-amber-300">
          <span className="font-semibold">Out of date</span>
          <span className="ml-2 text-amber-600 dark:text-amber-400">
            Analysis belongs to the previous run.
          </span>
        </div>
      )}
      <div className="grid h-full min-h-[180px] grid-cols-1 lg:grid-cols-[minmax(220px,0.9fr)_minmax(300px,1.1fr)] gap-3 p-3">
        <section className="min-h-0 flex flex-col gap-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-gray-600 dark:text-gray-300">
            <BarChart3 size={14} className="text-indigo-500" />
            <span>Histogram Section</span>
            <span className="ml-auto text-[10px] font-medium text-gray-400 dark:text-gray-500">
              {selectedStepLabel}
            </span>
          </div>
          <HistogramCanvas histogram={activeStepHistogram} channels={activeStepAnalysis.channels} />
        </section>
        <section className="min-h-0 flex flex-col gap-2">
          <div className="text-xs font-semibold text-gray-600 dark:text-gray-300">Stats</div>
          {metrics && (
            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="font-medium text-gray-500 dark:text-gray-400">vs Original:</span>
              <span
                className="px-1.5 py-0.5 rounded bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-mono"
                title="Mean Squared Error (0 = identical)"
              >
                MSE: {metrics.mse.toFixed(2)}
              </span>
              <span
                className="px-1.5 py-0.5 rounded bg-emerald-50 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-300 font-mono"
                title="Peak Signal-to-Noise Ratio in dB (higher = closer to original)"
              >
                PSNR: {metrics.psnr !== null ? `${metrics.psnr.toFixed(2)} dB` : "∞"}
              </span>
              <span
                className="px-1.5 py-0.5 rounded bg-sky-50 dark:bg-sky-900/30 text-sky-700 dark:text-sky-300 font-mono"
                title="Structural Similarity Index (1.0 = identical)"
              >
                SSIM: {metrics.ssim.toFixed(4)}
              </span>
            </div>
          )}
          <StatsGrid analysis={activeStepAnalysis} />
        </section>
      </div>
    </div>
  );
}
