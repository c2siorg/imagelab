import { useCallback, useEffect, useState } from "react";
import { X, CheckCircle2, XCircle, Trash2, Clock, RefreshCw } from "lucide-react";
import {
  deleteExecutionRecord,
  fetchExecutionHistory,
  type ExecutionSummary,
} from "../api/pipeline";

interface ExecutionHistoryModalProps {
  onClose: () => void;
}

type StatusFilter = "all" | "success" | "failed";

export default function ExecutionHistoryModal({ onClose }: ExecutionHistoryModalProps) {
  const [items, setItems] = useState<ExecutionSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadHistory = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const successParam = filter === "all" ? null : filter === "success";
        const data = await fetchExecutionHistory(
          { limit: 30, offset: 0, success: successParam },
          signal,
        );
        setItems(data.items);
        setTotal(data.total);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load execution history.");
      } finally {
        setLoading(false);
      }
    },
    [filter],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadHistory(controller.signal);
    return () => controller.abort();
  }, [loadHistory]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const handleDelete = async (executionId: string) => {
    setDeletingId(executionId);
    try {
      await deleteExecutionRecord(executionId);
      setItems((prev) => prev.filter((item) => item.execution_id !== executionId));
      setTotal((prev) => Math.max(0, prev - 1));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete execution record.");
    } finally {
      setDeletingId(null);
    }
  };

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
              disabled={loading}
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

        <div className="flex items-center gap-2 border-b border-slate-200 px-5 py-2.5 dark:border-slate-800">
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
            <ul className="space-y-2.5">
              {items.map((item) => (
                <li
                  key={item.execution_id}
                  className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-800/40"
                >
                  <div className="flex min-w-0 items-start gap-2.5">
                    {item.success ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                    ) : (
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                    )}
                    <div className="min-w-0">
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
                  </div>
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
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
