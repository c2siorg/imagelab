import { useCallback, useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Loader2,
  RefreshCw,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import {
  clearExecutionHistory,
  deleteExecutionRecord,
  fetchExecutionDetail,
  fetchExecutionHistory,
  type ExecutionDetail,
  type ExecutionSummary,
} from "../api/pipeline";
import ConfirmDialog from "./ConfirmDialog";

interface ExecutionHistoryModalProps {
  onClose: () => void;
}

type StatusFilter = "all" | "success" | "failed";

const PAGE_SIZE = 30;

function clearLabelForFilter(filter: StatusFilter): string {
  if (filter === "success") return "Clear succeeded";
  if (filter === "failed") return "Clear failed";
  return "Clear all";
}

export default function ExecutionHistoryModal({ onClose }: ExecutionHistoryModalProps) {
  const [items, setItems] = useState<ExecutionSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [clearing, setClearing] = useState(false);

  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [detailState, setDetailState] = useState<{
    id: string;
    data: ExecutionDetail | null;
    error: string | null;
    loading: boolean;
  } | null>(null);

  const loadMoreControllerRef = useRef<AbortController | null>(null);

  const loadHistory = useCallback(
    async (signal?: AbortSignal) => {
      loadMoreControllerRef.current?.abort();
      loadMoreControllerRef.current = null;
      setLoadingMore(false);
      setLoading(true);
      setError(null);
      try {
        const successParam = filter === "all" ? null : filter === "success";
        const data = await fetchExecutionHistory(
          { limit: PAGE_SIZE, offset: 0, success: successParam },
          signal,
        );
        if (signal?.aborted) return;
        setItems(data.items);
        setTotal(data.total);
      } catch (err) {
        if ((err as Error).name === "AbortError" || signal?.aborted) return;
        setError(err instanceof Error ? err.message : "Failed to load execution history.");
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [filter],
  );

  useEffect(() => {
    const controller = new AbortController();
    setExpandedId(null);
    setDetailState(null);
    void loadHistory(controller.signal);
    return () => {
      controller.abort();
      loadMoreControllerRef.current?.abort();
    };
  }, [loadHistory]);

  useEffect(() => {
    if (!expandedId) return;
    const controller = new AbortController();
    setDetailState({ id: expandedId, data: null, error: null, loading: true });

    fetchExecutionDetail(expandedId, controller.signal)
      .then((detail) => {
        if (!controller.signal.aborted) {
          setDetailState({ id: expandedId, data: detail, error: null, loading: false });
        }
      })
      .catch((err) => {
        if ((err as Error).name === "AbortError" || controller.signal.aborted) return;
        setDetailState({
          id: expandedId,
          data: null,
          error: err instanceof Error ? err.message : "Failed to load execution details.",
          loading: false,
        });
      });

    return () => controller.abort();
  }, [expandedId]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !showClearConfirm) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, showClearConfirm]);

  const handleLoadMore = async () => {
    loadMoreControllerRef.current?.abort();
    const controller = new AbortController();
    loadMoreControllerRef.current = controller;
    setLoadingMore(true);
    setError(null);
    try {
      const successParam = filter === "all" ? null : filter === "success";
      const data = await fetchExecutionHistory(
        { limit: PAGE_SIZE, offset: items.length, success: successParam },
        controller.signal,
      );
      if (controller.signal.aborted) return;
      setItems((prev) => {
        const seen = new Set(prev.map((entry) => entry.execution_id));
        const next = [...prev];
        for (const entry of data.items) {
          if (!seen.has(entry.execution_id)) {
            seen.add(entry.execution_id);
            next.push(entry);
          }
        }
        return next;
      });
      setTotal(data.total);
    } catch (err) {
      if ((err as Error).name === "AbortError" || controller.signal.aborted) return;
      setError(err instanceof Error ? err.message : "Failed to load more executions.");
    } finally {
      if (loadMoreControllerRef.current === controller) {
        loadMoreControllerRef.current = null;
        setLoadingMore(false);
      }
    }
  };

  const handleDelete = async (executionId: string) => {
    setDeletingId(executionId);
    try {
      await deleteExecutionRecord(executionId);
      setItems((prev) => prev.filter((item) => item.execution_id !== executionId));
      setTotal((prev) => Math.max(0, prev - 1));
      if (expandedId === executionId) {
        setExpandedId(null);
        setDetailState(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete execution record.");
    } finally {
      setDeletingId(null);
    }
  };

  const handleClearConfirm = async () => {
    setShowClearConfirm(false);
    setClearing(true);
    setError(null);
    try {
      const successParam = filter === "all" ? null : filter === "success";
      await clearExecutionHistory(successParam);
      setItems([]);
      setTotal(0);
      setExpandedId(null);
      setDetailState(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear execution history.");
    } finally {
      setClearing(false);
    }
  };

  const clearLabel = clearLabelForFilter(filter);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="execution-history-title"
    >
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <Clock className="h-5 w-5 text-indigo-500" />
            <h2
              id="execution-history-title"
              className="text-base font-semibold text-slate-900 dark:text-slate-100"
            >
              Execution History
            </h2>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
              {total}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadHistory()}
              disabled={loading || clearing}
              title="Refresh"
              aria-label="Refresh execution history"
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close"
              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 border-b border-slate-200 px-5 py-2.5 dark:border-slate-800">
          <div className="flex items-center gap-2">
            {(["all", "success", "failed"] as const).map((status) => (
              <button
                key={status}
                type="button"
                onClick={() => setFilter(status)}
                className={`rounded-md px-3 py-1 text-xs font-medium capitalize transition-colors ${
                  filter === status
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                {status}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setShowClearConfirm(true)}
            disabled={loading || clearing || total === 0}
            className="inline-flex items-center gap-1.5 rounded-md border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 transition-colors hover:bg-rose-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
          >
            <Trash2 className="h-3.5 w-3.5" />
            {clearing ? "Clearing..." : clearLabel}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {error && (
            <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/50 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </div>
          )}

          {loading && items.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
              Loading execution history...
            </p>
          ) : items.length === 0 ? (
            <p className="py-10 text-center text-sm text-slate-500 dark:text-slate-400">
              No execution records found.
            </p>
          ) : (
            <>
              <ul className="space-y-2.5">
                {items.map((item) => {
                  const isExpanded = expandedId === item.execution_id;
                  const activeDetail =
                    isExpanded && detailState?.id === item.execution_id ? detailState : null;
                  const steps = activeDetail?.data?.timings?.steps ?? [];
                  const maxStepMs = steps.reduce((max, s) => Math.max(max, s.duration_ms), 0);

                  return (
                    <li
                      key={item.execution_id}
                      className="rounded-lg border border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <div className="flex items-start justify-between gap-3 p-3">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedId((prev) =>
                              prev === item.execution_id ? null : item.execution_id,
                            )
                          }
                          aria-expanded={isExpanded}
                          aria-label={`Inspect execution ${item.execution_id}`}
                          className="flex min-w-0 flex-1 items-start gap-2.5 text-left"
                        >
                          {isExpanded ? (
                            <ChevronDown className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                          ) : (
                            <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                          )}
                          {item.success ? (
                            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                          ) : (
                            <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                          )}
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                              <span className="font-mono">{item.execution_id.slice(0, 8)}</span>
                              <span className="rounded bg-slate-200/70 px-1.5 py-0.5 text-[11px] uppercase text-slate-700 dark:bg-slate-700 dark:text-slate-300">
                                {item.image_format}
                              </span>
                              {item.duration_ms !== null && (
                                <span className="text-slate-500 dark:text-slate-400">
                                  {item.duration_ms.toFixed(1)} ms
                                </span>
                              )}
                            </div>
                            <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                              {new Date(item.created_at).toLocaleString()}
                            </p>
                            {!item.success && item.error && (
                              <p className="mt-1 truncate text-xs text-rose-600 dark:text-rose-400">
                                {item.step !== null ? `Step ${item.step}: ` : ""}
                                {item.error}
                              </p>
                            )}
                          </div>
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(item.execution_id)}
                          disabled={deletingId === item.execution_id}
                          aria-label={`Delete execution ${item.execution_id}`}
                          title="Delete record"
                          className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50 dark:hover:bg-rose-950/40 dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>

                      {isExpanded && (
                        <div className="border-t border-slate-200/80 bg-white/70 px-4 py-3 text-xs dark:border-slate-700/80 dark:bg-slate-900/50">
                          {activeDetail?.loading ? (
                            <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400">
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              Loading execution details...
                            </div>
                          ) : activeDetail?.error ? (
                            <p className="text-rose-600 dark:text-rose-400">{activeDetail.error}</p>
                          ) : activeDetail?.data ? (
                            <div className="space-y-2.5">
                              {activeDetail.data.error_block_id && (
                                <p className="text-[11px] text-rose-600 dark:text-rose-400">
                                  Failed block:{" "}
                                  <code className="rounded bg-rose-50 px-1 py-0.5 font-mono dark:bg-rose-950/50">
                                    {activeDetail.data.error_block_id}
                                  </code>
                                </p>
                              )}
                              {steps.length > 0 ? (
                                <div className="space-y-1.5">
                                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                                    Step Timings ({steps.length})
                                  </p>
                                  {steps.map((s) => {
                                    const width =
                                      maxStepMs > 0 ? (s.duration_ms / maxStepMs) * 100 : 0;
                                    return (
                                      <div
                                        key={`${s.step}-${s.operator_type}`}
                                        className="flex items-center gap-2 text-[11px] text-slate-600 dark:text-slate-300"
                                      >
                                        <span className="w-4 shrink-0 text-right text-slate-400">
                                          {s.step}.
                                        </span>
                                        <span className="min-w-0 flex-1 truncate font-mono">
                                          {s.operator_type}
                                        </span>
                                        <div className="h-1.5 w-20 shrink-0 rounded-full bg-slate-200 dark:bg-slate-700">
                                          <div
                                            className="h-full rounded-full bg-indigo-500"
                                            style={{ width: `${width}%` }}
                                          />
                                        </div>
                                        <span className="w-14 shrink-0 text-right font-mono text-slate-500 dark:text-slate-400">
                                          {s.duration_ms.toFixed(1)} ms
                                        </span>
                                      </div>
                                    );
                                  })}
                                </div>
                              ) : (
                                <p className="text-[11px] text-slate-500 dark:text-slate-400">
                                  No per-step timing data recorded for this run.
                                </p>
                              )}
                            </div>
                          ) : null}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>

              {items.length < total && (
                <div className="mt-4 flex justify-center">
                  <button
                    type="button"
                    onClick={() => void handleLoadMore()}
                    disabled={loadingMore}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-4 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                  >
                    {loadingMore && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    {loadingMore ? "Loading..." : `Load more (${total - items.length} remaining)`}
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>

      <ConfirmDialog
        isOpen={showClearConfirm}
        title={`${clearLabel}?`}
        message={
          filter === "all"
            ? `This will permanently delete all ${total} execution history record${total === 1 ? "" : "s"}.`
            : `This will permanently delete all ${total} ${filter} execution history record${total === 1 ? "" : "s"}.`
        }
        confirmLabel={clearLabel}
        variant="destructive"
        onConfirm={() => void handleClearConfirm()}
        onCancel={() => setShowClearConfirm(false)}
      />
    </div>
  );
}
