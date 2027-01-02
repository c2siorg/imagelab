import { useState, useMemo } from "react";
import * as Blockly from "blockly";
import {
  ChevronRight,
  ChevronDown,
  Image,
  Move,
  Palette,
  Pencil,
  Droplets,
  Filter,
  SlidersHorizontal,
  Scan,
  Shuffle,
  Zap,
  Layers,
  Package,
  Sparkles,
  Workflow,
  ScanFace,
  AudioWaveform,
  Images,
} from "lucide-react";
import type { CategoryInfo } from "../../blocks/categories";
import type { BlockPreview } from "../../hooks/useBlockPreviews";
import BlockItem from "./BlockItem";

const iconMap: Record<string, React.ComponentType<{ size?: number; color?: string }>> = {
  Image,
  Move,
  Palette,
  Pencil,
  Droplets,
  Filter,
  SlidersHorizontal,
  Scan,
  Shuffle,
  Zap,
  Layers,
  Package,
  Sparkles,
  Workflow,
  ScanFace,
  AudioWaveform,
  Images,
};

interface CategorySectionProps {
  category: CategoryInfo;
  workspace: Blockly.WorkspaceSvg | null;
  previews: Map<string, BlockPreview>;
  disabledTypes: Set<string>;
  defaultOpen?: boolean;
  searchQuery?: string;
  onEditMacro?: (macroId: string) => void;
  onDeleteMacro?: (macroId: string) => void;
}

export default function CategorySection({
  category,
  workspace,
  previews,
  disabledTypes,
  defaultOpen,
  searchQuery = "",
  onEditMacro,
  onDeleteMacro,
}: CategorySectionProps) {
  const [isOpen, setIsOpen] = useState(defaultOpen ?? false);
  const Icon = iconMap[category.icon];

  const isSearching = searchQuery.trim().length > 0;

  const filteredBlocks = useMemo(() => {
    if (!isSearching) return category.blocks;
    const lowerQuery = searchQuery.toLowerCase();
    return category.blocks.filter((b) => b.label.toLowerCase().includes(lowerQuery));
  }, [isSearching, searchQuery, category.blocks]);

  const effectiveOpen = isSearching ? filteredBlocks.length > 0 : isOpen;

  if (isSearching && filteredBlocks.length === 0) return null;

  return (
    <div className="border-b border-slate-100 dark:border-slate-800/80">
      <button
        type="button"
        onClick={() => {
          if (!isSearching) setIsOpen((prev) => !prev);
        }}
        aria-expanded={effectiveOpen}
        style={{ borderLeftColor: effectiveOpen ? category.colour : "transparent" }}
        className={`w-full flex items-center gap-2 px-3 py-2.5 border-l-[3px] transition-colors ${
          effectiveOpen
            ? "bg-slate-50/90 dark:bg-slate-800/50"
            : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
        } ${isSearching ? "cursor-default" : "cursor-pointer"}`}
      >
        {effectiveOpen ? (
          <ChevronDown
            size={14}
            className={isSearching ? "text-slate-200 dark:text-slate-600" : "text-slate-400"}
          />
        ) : (
          <ChevronRight
            size={14}
            className={isSearching ? "text-slate-200 dark:text-slate-600" : "text-slate-400"}
          />
        )}
        {Icon && (
          <span
            className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md"
            style={{ backgroundColor: `${category.colour}22` }}
          >
            <Icon size={14} color={category.colour} />
          </span>
        )}
        <span className="text-[13px] font-medium text-slate-700 dark:text-slate-200">
          {category.name}
        </span>
        <span className="ml-auto rounded-full bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 text-[10px] font-semibold text-slate-500 dark:text-slate-400">
          {isSearching
            ? `${filteredBlocks.length}/${category.blocks.length}`
            : category.blocks.length}
        </span>
      </button>
      {effectiveOpen && (
        <div className="pb-1 pl-2">
          {filteredBlocks.map((block) => (
            <BlockItem
              key={block.type}
              type={block.type}
              label={block.label}
              workspace={workspace}
              preview={previews.get(block.type)}
              disabled={disabledTypes.has(block.type)}
              onEdit={
                category.name === "Macros"
                  ? () => onEditMacro?.(block.type.slice("macro_".length))
                  : undefined
              }
              onDelete={
                category.name === "Macros"
                  ? () => onDeleteMacro?.(block.type.slice("macro_".length))
                  : undefined
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}
