import { useEffect, useState } from "react";
import type * as Blockly from "blockly";
import { categories } from "../../blocks/categories";
import { ArrowLeft, Check, Grid3x3, Loader2, Plus, Trash2, X } from "lucide-react";
import { MAX_SWEEP_VARIANTS, type SweepAxis, type SweepVariant } from "../../api/sweep";
import { extractExecutableGraph } from "../../hooks/usePipeline";
import {
  buildAxisValues,
  countVariants,
  decimalsFor,
  fitToField,
  getSweepableParams,
  useParameterSweep,
  type SweepableParam,
} from "../../hooks/useParameterSweep";
import { usePipelineStore } from "../../store/pipelineStore";
import { getCleanBlockDisplayName } from "../../utils/extractMacroGraph";

interface ParameterSweepModalProps {
  workspace: Blockly.WorkspaceSvg;
  onClose: () => void;
  /** Called after the chosen values were written into the block, to run the pipeline. */
  onApplied: () => void;
}

interface SweepTarget {
  blockId: string;
  label: string;
  params: SweepableParam[];
}

/** What the user typed for one axis. Number settings use min / max / steps. */
interface AxisDraft {
  param: string;
  min: string;
  max: string;
  steps: string;
}

const DEFAULT_STEPS = 4;
const BLOCK_LABELS = new Map(categories.flatMap((c) => c.blocks.map((b) => [b.type, b.label])));
// The largest thumbnail the backend returns, so the large view is not just a stretched grid cell
const THUMBNAIL_SIZE = 512;

// A saved macro (not a built-in block such as Parallel Blend): the backend replaces it with its
// own steps before running, so it can never be the block a sweep changes
const isSavedMacro = (type: string) => /^macro[_-]/.test(type) && !BLOCK_LABELS.has(type);

/** The blocks of the pipeline that have at least one setting to sweep. */
function findTargets(workspace: Blockly.WorkspaceSvg): SweepTarget[] {
  return extractExecutableGraph(workspace).nodes.flatMap((node) => {
    const block = workspace.getBlockById(node.id);
    const params = block && !isSavedMacro(block.type) ? getSweepableParams(block) : [];
    return block && params.length > 0
      ? [
          {
            blockId: block.id,
            label: BLOCK_LABELS.get(block.type) ?? getCleanBlockDisplayName(block),
            params,
          },
        ]
      : [];
  });
}

function draftFor(param: SweepableParam): AxisDraft {
  if (param.kind === "dropdown") return { param: param.name, min: "", max: "", steps: "" };
  const min = param.min ?? 0;
  const max = param.max ?? Math.max(param.value * 2, min + 10);
  return { param: param.name, min: String(min), max: String(max), steps: String(DEFAULT_STEPS) };
}

function axisValues(draft: AxisDraft, param: SweepableParam | undefined): SweepAxis["values"] {
  if (!param) return [];
  if (param.kind === "dropdown") return param.options;
  // An empty box is not 0: it gives no values, so Compare stays disabled
  if ([draft.min, draft.max, draft.steps].some((text) => text.trim() === "")) return [];
  const values = buildAxisValues(
    Number(draft.min),
    Number(draft.max),
    Number(draft.steps),
    // Without a precision the field takes decimals too (contrast, clip limit, scale)
    decimalsFor(param.precision),
  );
  // Show and send the values the block will really take when one is applied
  const fitted = values.map((value) => fitToField(value, param));
  return [...new Set(fitted.filter((value): value is number => value !== null))];
}

const paramLines = (params: SweepVariant["params"]) =>
  Object.entries(params).map(([name, value]) => `${name} = ${value}`);

const formatParams = (params: SweepVariant["params"]) => paramLines(params).join(", ");

const inputClass =
  "w-20 rounded-md border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 px-2 py-1 text-sm text-gray-700 dark:text-gray-200 focus:border-indigo-400 focus:outline-none";

const outlineButton =
  "inline-flex items-center justify-center gap-2 rounded-lg border border-gray-200 dark:border-gray-700 px-3 py-1.5 text-sm font-medium text-gray-600 dark:text-gray-300 transition-colors hover:bg-gray-50 dark:hover:bg-gray-700 disabled:cursor-not-allowed disabled:opacity-50";

export default function ParameterSweepModal({
  workspace,
  onClose,
  onApplied,
}: ParameterSweepModalProps) {
  const originalImage = usePipelineStore((state) => state.originalImage);
  const imageFormat = usePipelineStore((state) => state.imageFormat);
  const [targets] = useState(() => findTargets(workspace));
  const [blockId, setBlockId] = useState(targets[0]?.blockId ?? "");
  const [drafts, setDrafts] = useState<AxisDraft[]>(() =>
    targets[0] ? [draftFor(targets[0].params[0])] : [],
  );
  const [selected, setSelected] = useState<SweepVariant | null>(null);
  const { run, reset, status, result, error } = useParameterSweep();

  // Escape closes the modal
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const target = targets.find((candidate) => candidate.blockId === blockId);
  const paramFor = (name: string) => target?.params.find((param) => param.name === name);
  const axes: SweepAxis[] = drafts.map((draft) => ({
    param: draft.param,
    values: axisValues(draft, paramFor(draft.param)),
  }));
  const variantCount = countVariants(axes);
  const tooMany = variantCount > MAX_SWEEP_VARIANTS;
  const canRun =
    !!originalImage &&
    !!target &&
    axes.every((axis) => axis.values.length > 0) &&
    !tooMany &&
    status !== "running";

  const chooseBlock = (nextId: string) => {
    const next = targets.find((candidate) => candidate.blockId === nextId);
    setBlockId(nextId);
    setDrafts(next ? [draftFor(next.params[0])] : []);
    setSelected(null);
    reset();
  };

  const updateDraft = (index: number, change: Partial<AxisDraft>) =>
    setDrafts((current) =>
      current.map((draft, position) => (position === index ? { ...draft, ...change } : draft)),
    );

  const chooseParam = (index: number, name: string) => {
    const param = paramFor(name);
    if (param)
      setDrafts((current) => current.map((draft, i) => (i === index ? draftFor(param) : draft)));
  };

  const addAxis = () => {
    const unused = target?.params.find((param) => !drafts.some((d) => d.param === param.name));
    if (unused) setDrafts((current) => [...current, draftFor(unused)]);
  };

  const removeAxis = (index: number) =>
    setDrafts((current) => current.filter((_, position) => position !== index));

  const runSweep = () => {
    if (!canRun || !originalImage) return;
    setSelected(null);
    void run({
      image: originalImage,
      image_format: imageFormat,
      graph: extractExecutableGraph(workspace),
      target_block_id: blockId,
      axes,
      thumbnail_max_size: THUMBNAIL_SIZE,
    });
  };

  const applySelected = () => {
    const block = workspace.getBlockById(blockId);
    if (!block || !selected) return;
    for (const [name, value] of Object.entries(selected.params)) block.setFieldValue(value, name);
    onApplied();
    onClose();
  };

  // With two settings the grid has one row per value of the first and one column per value
  // of the second: the backend returns the combinations in that order (the first changes slowest).
  const resultParams = result?.variants[0] ? Object.keys(result.variants[0].params) : [];
  const columns =
    resultParams.length === 2
      ? new Set(result?.variants.map((variant) => variant.params[resultParams[1]])).size
      : Math.min(result?.variants.length ?? 1, 4);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 px-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Compare variants"
        className="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl bg-white dark:bg-gray-800 shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-gray-200 dark:border-gray-700 px-5 py-4">
          <div className="flex items-center gap-2">
            <Grid3x3 size={18} className="text-indigo-600" />
            <h2 className="text-sm font-semibold text-gray-800 dark:text-gray-100">
              Compare Variants
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-gray-400 dark:text-gray-500 transition-colors hover:bg-gray-100 dark:hover:bg-gray-700 hover:text-gray-600 dark:hover:text-gray-200"
            aria-label="Close compare variants"
          >
            <X size={16} />
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto p-5">
          {targets.length === 0 ? (
            <p className="text-sm text-gray-500 dark:text-gray-400">
              None of the blocks in this pipeline has a number or a choice to compare.
            </p>
          ) : (
            <>
              <div className="flex flex-wrap items-end gap-4">
                <label className="flex flex-col gap-1 text-xs font-medium text-gray-500 dark:text-gray-400">
                  Block
                  <select
                    value={blockId}
                    onChange={(event) => chooseBlock(event.target.value)}
                    className="rounded-md border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 px-2 py-1.5 text-sm text-gray-700 dark:text-gray-200"
                  >
                    {targets.map((candidate) => (
                      <option key={candidate.blockId} value={candidate.blockId}>
                        {candidate.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {drafts.map((draft, index) => {
                const param = paramFor(draft.param);
                const values = axes[index].values;
                const axisName = `Setting ${index + 1}`;
                return (
                  <div
                    key={index}
                    role="group"
                    aria-label={axisName}
                    className="flex flex-wrap items-end gap-3 rounded-lg border border-gray-100 dark:border-gray-700 bg-gray-50 dark:bg-gray-900/40 p-3"
                  >
                    <label className="flex flex-col gap-1 text-xs font-medium text-gray-500 dark:text-gray-400">
                      {axisName}
                      <select
                        value={draft.param}
                        onChange={(event) => chooseParam(index, event.target.value)}
                        className="rounded-md border border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-800 px-2 py-1.5 text-sm text-gray-700 dark:text-gray-200"
                      >
                        {target?.params
                          .filter(
                            (option) =>
                              option.name === draft.param ||
                              !drafts.some((other) => other.param === option.name),
                          )
                          .map((option) => (
                            <option key={option.name} value={option.name}>
                              {option.label}
                            </option>
                          ))}
                      </select>
                    </label>

                    {param?.kind === "number" && (
                      <>
                        {(["min", "max", "steps"] as const).map((key) => (
                          <label
                            key={key}
                            className="flex flex-col gap-1 text-xs font-medium capitalize text-gray-500 dark:text-gray-400"
                          >
                            {key}
                            <input
                              type="number"
                              value={draft[key]}
                              min={key === "steps" ? 1 : undefined}
                              onChange={(event) =>
                                updateDraft(index, { [key]: event.target.value })
                              }
                              className={inputClass}
                            />
                          </label>
                        ))}
                      </>
                    )}

                    <p className="min-w-0 flex-1 truncate pb-1.5 text-xs text-gray-500 dark:text-gray-400">
                      {values.length > 0 ? values.join(", ") : "No values"}
                    </p>

                    {index > 0 && (
                      <button
                        type="button"
                        onClick={() => removeAxis(index)}
                        className="rounded p-1.5 text-gray-400 dark:text-gray-500 transition-colors hover:bg-gray-100 dark:hover:bg-gray-700 hover:text-gray-600 dark:hover:text-gray-200"
                        aria-label={`Remove ${axisName.toLowerCase()}`}
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                );
              })}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  {drafts.length < 2 && (target?.params.length ?? 0) > 1 && (
                    <button type="button" onClick={addAxis} className={outlineButton}>
                      <Plus size={14} />
                      Add a second setting
                    </button>
                  )}
                  <span
                    className={`text-xs ${tooMany ? "text-red-600 dark:text-red-400" : "text-gray-500 dark:text-gray-400"}`}
                  >
                    {variantCount} of at most {MAX_SWEEP_VARIANTS} variants
                  </span>
                </div>
                <button
                  type="button"
                  onClick={runSweep}
                  disabled={!canRun}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {status === "running" ? (
                    <Loader2 size={14} className="animate-spin" />
                  ) : (
                    <Grid3x3 size={14} />
                  )}
                  {status === "running" ? "Comparing…" : "Compare"}
                </button>
              </div>

              {!originalImage && (
                <div
                  role="alert"
                  className="rounded-lg border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/30 px-3 py-2 text-sm text-amber-800 dark:text-amber-300"
                >
                  Load an image first: the variants are made from it.
                </div>
              )}
              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-3 py-2 text-sm text-red-700 dark:text-red-300"
                >
                  {error}
                </div>
              )}
            </>
          )}

          {result && selected && (
            <div className="space-y-3">
              <img
                src={`data:image/${selected.image_format};base64,${selected.image}`}
                alt={`Variant ${formatParams(selected.params)}`}
                className="mx-auto max-h-[60vh] w-full max-w-2xl rounded-lg bg-gray-950 object-contain"
              />
              <div className="flex items-center justify-between gap-2">
                <button type="button" onClick={() => setSelected(null)} className={outlineButton}>
                  <ArrowLeft size={14} />
                  Back to all variants
                </button>
                <span className="text-sm text-gray-600 dark:text-gray-300">
                  {formatParams(selected.params)}
                </span>
                <button
                  type="button"
                  onClick={applySelected}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
                >
                  <Check size={14} />
                  Apply to Workspace
                </button>
              </div>
            </div>
          )}

          {result && !selected && (
            <div className="space-y-2">
              <p className="text-xs text-gray-500 dark:text-gray-400">
                {result.variants.length} variants in {Math.round(result.total_ms)} ms. Click one to
                see it larger and apply it.
              </p>
              <div
                className="grid gap-3"
                style={{
                  gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`,
                }}
              >
                {result.variants.map((variant) => {
                  const label = formatParams(variant.params);
                  return variant.error || !variant.image ? (
                    <div
                      key={label}
                      className="flex aspect-square flex-col justify-between rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 p-2 text-xs text-red-700 dark:text-red-300"
                    >
                      <span className="font-medium">{label}</span>
                      <span>{variant.error ?? "No image was returned."}</span>
                    </div>
                  ) : (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setSelected(variant)}
                      aria-label={`Show ${label}`}
                      className="group relative overflow-hidden rounded-lg border border-gray-200 dark:border-gray-700 bg-gray-950 text-left transition-colors hover:border-indigo-400"
                    >
                      <img
                        src={`data:image/${variant.image_format};base64,${variant.image}`}
                        alt=""
                        className="aspect-square w-full object-contain"
                      />
                      <span className="absolute right-1 top-1 rounded bg-black/60 px-1.5 py-0.5 text-[10px] font-medium text-white">
                        {Math.round(variant.latency_ms)} ms
                      </span>
                      {/* One line per setting, so the second one is not cut off */}
                      <span className="block bg-white dark:bg-gray-800 px-2 py-1 text-xs text-gray-600 dark:text-gray-300">
                        {paramLines(variant.params).map((line) => (
                          <span key={line} className="block truncate">
                            {line}
                          </span>
                        ))}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
