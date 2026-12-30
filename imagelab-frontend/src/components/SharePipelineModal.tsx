import { useCallback, useEffect, useState } from "react";
import * as Blockly from "blockly";
import { Check, Copy, Link2, Loader2, Share2, Trash2, X } from "lucide-react";
import { usePipelineStore } from "../store/pipelineStore";
import {
  createShareToken,
  listPipelineShares,
  revokePipelineShare,
  type PipelineShareSummary,
} from "../api/persistence";
import {
  buildShareUrl,
  computeShareExpiresAt,
  SHARE_EXPIRY_LABELS,
  type ShareExpiryOption,
} from "../utils/shareUrl";
import ConfirmDialog from "./ConfirmDialog";

const PERMISSION_LABELS: Record<PipelineShareSummary["permission"], string> = {
  view: "View",
  clone: "Clone",
  edit: "Edit",
};

interface SharePipelineModalProps {
  workspace: Blockly.WorkspaceSvg | null;
  onClose: () => void;
  onSaveFirst?: () => void;
}

export default function SharePipelineModal({
  workspace,
  onClose,
  onSaveFirst,
}: SharePipelineModalProps) {
  const {
    currentPipelineId,
    currentPipelineName,
    currentVersionNumber,
    workspaceDirty,
    isReadOnly,
  } = usePipelineStore();

  const [permission, setPermission] = useState<"view" | "clone" | "edit">("view");
  const [expiry, setExpiry] = useState<ShareExpiryOption>("none");
  const [shareUrl, setShareUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shares, setShares] = useState<PipelineShareSummary[]>([]);
  const [sharesLoading, setSharesLoading] = useState(false);
  const [sharesError, setSharesError] = useState<string | null>(null);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [pendingRevoke, setPendingRevoke] = useState<PipelineShareSummary | null>(null);

  const loadShares = useCallback(
    async (signal?: AbortSignal) => {
      if (!currentPipelineId || isReadOnly) {
        setShares([]);
        return;
      }
      setSharesLoading(true);
      setSharesError(null);
      try {
        const data = await listPipelineShares(currentPipelineId, signal);
        if (!signal?.aborted) {
          setShares(data);
        }
      } catch (err) {
        if ((err as Error).name === "AbortError" || signal?.aborted) return;
        setSharesError(err instanceof Error ? err.message : "Failed to load share links");
      } finally {
        if (!signal?.aborted) {
          setSharesLoading(false);
        }
      }
    },
    [currentPipelineId, isReadOnly],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadShares(controller.signal);
    return () => controller.abort();
  }, [loadShares]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !pendingRevoke) onClose();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onClose, pendingRevoke]);

  const handleGenerate = async () => {
    if (!currentPipelineId || currentVersionNumber === null) return;

    setIsGenerating(true);
    setError(null);
    setShareUrl(null);
    setCopied(false);
    setCopyError(null);

    try {
      const { token } = await createShareToken(currentPipelineId, {
        version_number: currentVersionNumber,
        permission,
        expires_at: computeShareExpiresAt(expiry),
      });
      setShareUrl(buildShareUrl(token));
      void loadShares();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate share link");
    } finally {
      setIsGenerating(false);
    }
  };

  const handleRevokeConfirm = async () => {
    if (!currentPipelineId || !pendingRevoke) return;
    const target = pendingRevoke;
    setPendingRevoke(null);
    setRevokingId(target.id);
    setSharesError(null);
    try {
      await revokePipelineShare(currentPipelineId, target.id);
      setShares((prev) => prev.filter((item) => item.id !== target.id));
    } catch (err) {
      setSharesError(err instanceof Error ? err.message : "Failed to revoke share link");
    } finally {
      setRevokingId(null);
    }
  };

  const handleCopy = async () => {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setCopyError(null);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopyError("Could not copy to clipboard. Please select and copy manually.");
    }
  };

  const needsSave = !currentPipelineId || currentVersionNumber === null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-xs"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Share Pipeline"
        className="flex max-h-[85vh] w-full max-w-md mx-4 flex-col overflow-hidden rounded-xl border border-gray-200 bg-white shadow-2xl dark:border-gray-700 dark:bg-gray-800"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex flex-shrink-0 items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-800/50">
          <div className="flex items-center gap-2">
            <Share2 size={18} className="text-indigo-500" />
            <h2 className="text-sm font-semibold text-gray-800 dark:text-gray-100">
              Share Pipeline
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded cursor-pointer hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 transition-colors"
            title="Close"
            aria-label="Close"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5 min-h-0">
          {isReadOnly && (
            <div className="p-3 text-xs bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/50 text-amber-700 dark:text-amber-300 rounded-lg">
              Shared view-only pipelines cannot be re-shared.
            </div>
          )}

          {needsSave ? (
            <div className="space-y-3">
              <p className="text-xs text-gray-600 dark:text-gray-300">
                Save your pipeline first to generate a secure share link for a specific version.
              </p>
              {onSaveFirst && (
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onSaveFirst();
                  }}
                  className="w-full py-2 px-3 rounded-lg cursor-pointer text-sm font-medium text-white bg-indigo-500 hover:bg-indigo-600 transition-colors"
                >
                  Save Pipeline First
                </button>
              )}
            </div>
          ) : (
            <>
              <div className="p-3 bg-indigo-50/50 dark:bg-indigo-950/20 border border-indigo-100 dark:border-indigo-900/50 rounded-lg">
                <p className="text-xs text-indigo-700 dark:text-indigo-300">
                  Sharing <span className="font-semibold">{currentPipelineName}</span> at{" "}
                  <span className="font-semibold">v{currentVersionNumber}</span>.
                  {workspaceDirty && (
                    <span className="block mt-1 text-amber-700 dark:text-amber-300">
                      You have unsaved changes. The link will point to the last saved version, not
                      your current edits.
                    </span>
                  )}
                </p>
              </div>

              <div className="space-y-2">
                <p className="text-xs font-semibold text-gray-700 dark:text-gray-200 uppercase tracking-wide">
                  Permission
                </p>
                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    onClick={() => setPermission("view")}
                    className={`py-2 px-3 rounded-lg text-xs font-medium border transition-colors ${
                      permission === "view"
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 text-indigo-700 dark:text-indigo-300"
                        : "border-gray-200 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                    }`}
                  >
                    View only
                  </button>
                  <button
                    type="button"
                    onClick={() => setPermission("clone")}
                    className={`py-2 px-3 rounded-lg text-xs font-medium border transition-colors ${
                      permission === "clone"
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 text-indigo-700 dark:text-indigo-300"
                        : "border-gray-200 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                    }`}
                  >
                    Allow clone
                  </button>
                  <button
                    type="button"
                    onClick={() => setPermission("edit")}
                    className={`py-2 px-3 rounded-lg text-xs font-medium border transition-colors ${
                      permission === "edit"
                        ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 text-indigo-700 dark:text-indigo-300"
                        : "border-gray-200 dark:border-gray-600 text-gray-600 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700"
                    }`}
                  >
                    Allow edit
                  </button>
                </div>
                <p className="text-[11px] text-gray-400 dark:text-gray-500">
                  {permission === "view"
                    ? "Recipients can open this exact version read-only."
                    : permission === "clone"
                      ? "Recipients can duplicate this version into their own pipeline."
                      : "Recipients can add new versions to this same pipeline."}
                </p>
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="share-expiry"
                  className="text-xs font-semibold text-gray-700 dark:text-gray-200 uppercase tracking-wide"
                >
                  Link Expiry
                </label>
                <select
                  id="share-expiry"
                  value={expiry}
                  onChange={(e) => setExpiry(e.target.value as ShareExpiryOption)}
                  className="w-full text-xs bg-gray-50 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg px-3 py-2 text-gray-700 dark:text-gray-200 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 focus:border-indigo-500"
                  disabled={isGenerating}
                >
                  {(Object.keys(SHARE_EXPIRY_LABELS) as ShareExpiryOption[]).map((option) => (
                    <option key={option} value={option}>
                      {SHARE_EXPIRY_LABELS[option]}
                    </option>
                  ))}
                </select>
              </div>

              {error && <p className="text-xs text-red-500">{error}</p>}

              <button
                type="button"
                onClick={handleGenerate}
                disabled={!workspace || isGenerating || isReadOnly}
                className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-lg cursor-pointer text-sm font-medium text-white bg-indigo-500 hover:bg-indigo-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isGenerating ? (
                  <>
                    <Loader2 size={14} className="animate-spin" />
                    Generating...
                  </>
                ) : (
                  <>
                    <Link2 size={14} />
                    Generate Share Link
                  </>
                )}
              </button>

              {shareUrl && (
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <input
                      readOnly
                      value={shareUrl}
                      aria-label="Generated share link"
                      className="flex-1 text-xs font-mono bg-gray-50 dark:bg-gray-700 border border-gray-200 dark:border-gray-600 rounded-lg px-3 py-2 text-gray-700 dark:text-gray-200 truncate"
                    />
                    <button
                      type="button"
                      onClick={handleCopy}
                      className="flex items-center gap-1.5 px-3 py-2 rounded-lg cursor-pointer text-xs font-medium border border-gray-200 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700 transition-colors text-gray-600 dark:text-gray-300"
                      title="Copy share link"
                      aria-label="Copy share link"
                    >
                      {copied ? (
                        <Check size={14} className="text-green-500" aria-hidden="true" />
                      ) : (
                        <Copy size={14} aria-hidden="true" />
                      )}
                      {copied ? "Copied!" : "Copy"}
                    </button>
                  </div>
                  {copyError && <p className="text-xs text-red-500">{copyError}</p>}
                  <p className="text-[11px] text-gray-400 dark:text-gray-500">
                    This link opens the saved version.
                  </p>
                </div>
              )}

              {!isReadOnly && (
                <div className="border-t border-gray-200 pt-4 space-y-2.5 dark:border-gray-700">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <p className="text-xs font-semibold text-gray-700 dark:text-gray-200 uppercase tracking-wide">
                        Share Links
                      </p>
                      <span className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-medium text-gray-600 dark:bg-gray-700 dark:text-gray-300">
                        {shares.length}
                      </span>
                    </div>
                  </div>

                  {sharesError && <p className="text-xs text-red-500">{sharesError}</p>}

                  {sharesLoading && shares.length === 0 ? (
                    <div className="flex items-center gap-2 py-3 text-xs text-gray-400 dark:text-gray-500">
                      <Loader2 size={14} className="animate-spin" />
                      Loading share links...
                    </div>
                  ) : shares.length === 0 ? (
                    <p className="py-2 text-xs text-gray-400 dark:text-gray-500">
                      No share links created yet.
                    </p>
                  ) : (
                    <ul className="space-y-2">
                      {shares.map((share) => (
                        <li
                          key={share.id}
                          className="flex items-center justify-between gap-3 rounded-lg border border-gray-200 bg-gray-50/70 px-3 py-2.5 dark:border-gray-700 dark:bg-gray-700/40"
                        >
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                                v{share.version_number}
                              </span>
                              <span className="rounded bg-gray-200/80 px-1.5 py-0.5 text-[10px] font-medium text-gray-700 dark:bg-gray-600 dark:text-gray-200">
                                {PERMISSION_LABELS[share.permission]}
                              </span>
                              {share.is_expired && (
                                <span className="rounded bg-red-100 px-1.5 py-0.5 text-[10px] font-medium text-red-700 dark:bg-red-950/60 dark:text-red-300">
                                  Expired
                                </span>
                              )}
                            </div>
                            <p className="mt-1 text-[10px] text-gray-500 dark:text-gray-400">
                              {share.expires_at
                                ? `${share.is_expired ? "Expired" : "Expires"} ${new Date(share.expires_at).toLocaleDateString()}`
                                : `Created ${new Date(share.created_at).toLocaleDateString()}`}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => setPendingRevoke(share)}
                            disabled={revokingId === share.id}
                            aria-label={`Revoke ${share.permission} share link for v${share.version_number}`}
                            title="Revoke share link"
                            className="rounded-lg p-1.5 text-gray-400 hover:bg-red-50 hover:text-red-500 disabled:opacity-50 dark:hover:bg-red-950/30 dark:hover:text-red-400 transition-colors cursor-pointer"
                          >
                            {revokingId === share.id ? (
                              <Loader2 size={14} className="animate-spin" />
                            ) : (
                              <Trash2 size={14} />
                            )}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      <ConfirmDialog
        isOpen={pendingRevoke !== null}
        title="Revoke Share Link?"
        message={
          pendingRevoke
            ? `Anyone with this ${PERMISSION_LABELS[pendingRevoke.permission].toLowerCase()} link for v${pendingRevoke.version_number} will immediately lose access.`
            : ""
        }
        confirmLabel="Revoke"
        cancelLabel="Cancel"
        variant="destructive"
        onConfirm={() => void handleRevokeConfirm()}
        onCancel={() => setPendingRevoke(null)}
      />
    </div>
  );
}
