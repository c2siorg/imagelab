import { useEffect, useMemo, useRef, useState } from "react";
import * as Blockly from "blockly";
import { Search, X } from "lucide-react";
import { categories } from "../blocks/categories";
import { operatorDocs } from "../data/operatorDocs";
import { isSingletonBlockPresent } from "../utils/blockLimits";

interface QuickBlockSearchModalProps {
  isOpen: boolean;
  onClose: () => void;
  workspace: Blockly.WorkspaceSvg | null;
}

interface SearchEntry {
  type: string;
  name: string;
  category: string;
  description: string;
}

const ALL_ENTRIES: SearchEntry[] = categories.flatMap((cat) =>
  cat.blocks.map((block) => ({
    type: block.type,
    name: block.label,
    category: cat.name,
    description: operatorDocs[block.type]?.description ?? "",
  })),
);

export default function QuickBlockSearchModal({
  isOpen,
  onClose,
  workspace,
}: QuickBlockSearchModalProps) {
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const selectedItemRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return ALL_ENTRIES.slice(0, 12);
    return ALL_ENTRIES.filter(
      (entry) =>
        entry.name.toLowerCase().includes(q) ||
        entry.type.toLowerCase().includes(q) ||
        entry.category.toLowerCase().includes(q) ||
        entry.description.toLowerCase().includes(q),
    ).slice(0, 12);
  }, [query]);

  useEffect(() => {
    if (isOpen) {
      previousFocusRef.current = document.activeElement as HTMLElement | null;
      setTimeout(() => inputRef.current?.focus(), 0);
    }
  }, [isOpen]);

  useEffect(() => {
    if (isOpen && selectedItemRef.current?.scrollIntoView) {
      selectedItemRef.current.scrollIntoView({ block: "nearest" });
    }
  }, [isOpen, selectedIndex]);

  if (!isOpen) return null;

  const handleClose = () => {
    setQuery("");
    setSelectedIndex(0);
    onClose();
    previousFocusRef.current?.focus?.();
  };

  const isDisabled = (blockType: string): boolean =>
    Boolean(workspace && isSingletonBlockPresent(workspace, blockType));

  const insertBlock = (blockType: string) => {
    if (workspace) {
      if (isSingletonBlockPresent(workspace, blockType)) {
        return;
      }
      Blockly.Events.setGroup(true);
      try {
        const block = workspace.newBlock(blockType);
        block.initSvg();
        block.render();
        const viewMetrics = workspace.getMetricsManager?.().getViewMetrics(true);
        const offset = ((workspace.getAllBlocks?.(false).length ?? 0) % 6) * 24;
        const x = (viewMetrics?.left ?? 0) + 60 + offset;
        const y = (viewMetrics?.top ?? 0) + 60 + offset;
        block.moveBy(x, y);
        workspace.centerOnBlock(block.id);
      } finally {
        Blockly.Events.setGroup(false);
      }
    }
    handleClose();
  };

  const handleKeyDown: React.KeyboardEventHandler<HTMLInputElement> = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      handleClose();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelectedIndex((prev) => (results.length ? (prev + 1) % results.length : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelectedIndex((prev) =>
        results.length ? (prev - 1 + results.length) % results.length : 0,
      );
    } else if (e.key === "Enter" && results[selectedIndex]) {
      e.preventDefault();
      insertBlock(results[selectedIndex].type);
    }
  };

  const handleDialogKeyDown: React.KeyboardEventHandler<HTMLDivElement> = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      handleClose();
    } else if (e.key === "Tab") {
      e.preventDefault();
      if (document.activeElement === inputRef.current) {
        closeBtnRef.current?.focus();
      } else {
        inputRef.current?.focus();
      }
    }
  };

  const activeOptionId = results[selectedIndex]
    ? `qbs-opt-${results[selectedIndex].type}`
    : undefined;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-20 bg-black/40 backdrop-blur-xs"
      onClick={handleClose}
      onKeyDown={handleDialogKeyDown}
      role="dialog"
      aria-modal="true"
      aria-label="Quick Block Search"
    >
      <div
        className="w-full max-w-lg mx-4 bg-white dark:bg-gray-800 rounded-xl shadow-2xl border border-gray-200 dark:border-gray-700 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 px-3 py-2.5 border-b border-gray-200 dark:border-gray-700">
          <Search size={16} className="text-gray-400 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            role="combobox"
            aria-expanded="true"
            aria-controls="quick-block-search-listbox"
            aria-activedescendant={activeOptionId}
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder="Search blocks (e.g. Canny, Blur, K-Means)..."
            className="w-full bg-transparent text-sm text-gray-800 dark:text-gray-100 placeholder-gray-400 focus:outline-none"
            aria-label="Search blocks"
          />
          <button
            ref={closeBtnRef}
            type="button"
            onClick={handleClose}
            className="p-1 rounded text-gray-400 hover:text-gray-600 dark:hover:text-gray-200"
            aria-label="Close quick block search"
          >
            <X size={14} />
          </button>
        </div>

        <ul
          id="quick-block-search-listbox"
          role="listbox"
          className="max-h-72 overflow-y-auto divide-y divide-gray-100 dark:divide-gray-700/60"
        >
          {results.length === 0 ? (
            <li className="px-4 py-6 text-center text-xs text-gray-400">
              No matching blocks found.
            </li>
          ) : (
            results.map((entry, idx) => {
              const disabled = isDisabled(entry.type);
              return (
                <li key={entry.type} role="none">
                  <button
                    id={`qbs-opt-${entry.type}`}
                    ref={idx === selectedIndex ? selectedItemRef : null}
                    type="button"
                    role="option"
                    aria-selected={idx === selectedIndex}
                    disabled={disabled}
                    onClick={() => insertBlock(entry.type)}
                    onMouseEnter={() => setSelectedIndex(idx)}
                    className={`w-full text-left px-4 py-2.5 flex flex-col gap-0.5 transition-colors ${
                      disabled
                        ? "opacity-50 cursor-not-allowed"
                        : idx === selectedIndex
                          ? "bg-indigo-50 dark:bg-indigo-900/40 cursor-pointer"
                          : "hover:bg-gray-50 dark:hover:bg-gray-700/50 cursor-pointer"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-gray-800 dark:text-gray-100">
                        {entry.name}
                        {disabled && (
                          <span className="ml-2 text-[10px] font-normal text-amber-600 dark:text-amber-400">
                            (Already in workspace)
                          </span>
                        )}
                      </span>
                      <span className="text-[10px] font-mono text-gray-400 dark:text-gray-500">
                        {entry.type}
                      </span>
                    </div>
                    {entry.description && (
                      <p className="text-xs text-gray-500 dark:text-gray-400 line-clamp-1">
                        {entry.description}
                      </p>
                    )}
                  </button>
                </li>
              );
            })
          )}
        </ul>
      </div>
    </div>
  );
}
