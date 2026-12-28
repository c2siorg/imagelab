import { useCallback, useEffect, useRef, useState } from "react";
import type * as Blockly from "blockly";
import {
  MAX_SWEEP_VARIANTS,
  runParameterSweep,
  type SweepRequest,
  type SweepResponse,
} from "../api/sweep";
import { cleanFieldLabel } from "../utils/macroFieldKeys";

/** A block setting that can be swept: a number field or a dropdown. */
export type SweepableParam =
  | {
      kind: "number";
      name: string;
      label: string;
      value: number;
      min?: number;
      max?: number;
      precision?: number;
      /** The field's own validator (e.g. odd kernel sizes): the value it keeps, or null if it refuses it. */
      validate?: (value: number) => number | null;
    }
  | { kind: "dropdown"; name: string; label: string; value: string; options: string[] };

interface NumberFieldLike {
  getMin(): number;
  getMax(): number;
  getPrecision(): number;
  getValidator?(): ((this: unknown, value: number) => unknown) | null;
}

interface DropdownFieldLike {
  getOptions(useCache?: boolean): unknown[];
}

const isNumberField = (field: unknown): field is NumberFieldLike =>
  typeof (field as NumberFieldLike).getMin === "function";

const isDropdownField = (field: unknown): field is DropdownFieldLike =>
  typeof (field as DropdownFieldLike).getOptions === "function";

/** The number and dropdown fields of a block, in the order they appear on it. */
export function getSweepableParams(block: Blockly.Block): SweepableParam[] {
  const params: SweepableParam[] = [];
  for (const input of block.inputList) {
    for (const field of input.fieldRow) {
      if (!field.name) continue;
      const label = cleanFieldLabel(field.name);
      if (isNumberField(field)) {
        const min = field.getMin();
        const max = field.getMax();
        const precision = field.getPrecision();
        const validator = field.getValidator?.();
        params.push({
          kind: "number",
          name: field.name,
          label,
          value: Number(field.getValue()),
          min: Number.isFinite(min) ? min : undefined,
          max: Number.isFinite(max) ? max : undefined,
          precision: precision || undefined,
          // Blockly keeps the value as is when a validator returns undefined, and refuses it on null
          validate: validator
            ? (value) => {
                const kept = validator.call(field, value);
                return kept === null ? null : kept === undefined ? value : Number(kept);
              }
            : undefined,
        });
      } else if (isDropdownField(field)) {
        const options = field
          .getOptions(false)
          .map((option) => (Array.isArray(option) ? option[1] : null))
          .filter((value): value is string => typeof value === "string");
        params.push({
          kind: "dropdown",
          name: field.name,
          label,
          value: String(field.getValue()),
          options,
        });
      }
    }
  }
  return params;
}

/** How many decimal places a field's precision allows (0.1 → 1, 1 → 0, none → 2). */
export function decimalsFor(precision?: number): number {
  if (!precision) return 2;
  const [, fraction = ""] = String(precision).split(".");
  return fraction.length;
}

/**
 * `steps` evenly spaced values from `min` to `max` (both included), rounded to `decimals`.
 * Values that become equal after rounding are kept once.
 */
export function buildAxisValues(min: number, max: number, steps: number, decimals = 0): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max) || !(steps >= 1)) return [];
  const round = (value: number) => Number(value.toFixed(decimals));
  // More values than the backend accepts are never needed, and a huge count would freeze the tab
  const count = Math.min(Math.floor(steps), MAX_SWEEP_VARIANTS + 1);
  if (count === 1 || min === max) return [round(min)];
  const gap = (max - min) / (count - 1);
  const values = Array.from({ length: count }, (_, index) => round(min + gap * index));
  return [...new Set(values)];
}

/**
 * The value a number field keeps after setFieldValue: clamped to min and max, rounded to the
 * precision, then passed through the field's own validator. null when the validator refuses it.
 */
export function fitToField(
  value: number,
  field: {
    min?: number;
    max?: number;
    precision?: number;
    validate?: (value: number) => number | null;
  },
): number | null {
  let fitted = Math.min(Math.max(value, field.min ?? -Infinity), field.max ?? Infinity);
  if (field.precision) {
    fitted = Math.round(fitted / field.precision) * field.precision;
    fitted = Number(fitted.toFixed(decimalsFor(field.precision)));
  }
  return field.validate ? field.validate(fitted) : fitted;
}

/** How many combinations the axes make (each value of one axis with each of the other). */
export function countVariants(axes: { values: unknown[] }[]): number {
  return axes.length === 0 ? 0 : axes.reduce((total, axis) => total * axis.values.length, 1);
}

export type SweepStatus = "idle" | "running" | "done" | "error";

/** Sends a sweep and keeps its result; a newer sweep replaces the reply of an older one. */
export function useParameterSweep() {
  const [status, setStatus] = useState<SweepStatus>("idle");
  const [result, setResult] = useState<SweepResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const latestRequestRef = useRef(0);

  const run = useCallback(async (request: SweepRequest) => {
    const requestId = ++latestRequestRef.current;
    setStatus("running");
    setError(null);
    setResult(null);
    try {
      const response = await runParameterSweep(request);
      if (requestId !== latestRequestRef.current) return;
      setResult(response);
      setStatus("done");
    } catch (failure) {
      if (requestId !== latestRequestRef.current) return;
      setError(failure instanceof Error ? failure.message : "The parameter sweep failed.");
      setStatus("error");
    }
  }, []);

  // A reply that arrives after the modal closed is ignored
  useEffect(() => {
    const latest = latestRequestRef;
    return () => {
      latest.current += 1;
    };
  }, []);

  // Forget the last result and ignore a reply that is still on its way (another block was chosen)
  const reset = useCallback(() => {
    latestRequestRef.current += 1;
    setStatus("idle");
    setResult(null);
    setError(null);
  }, []);

  return { run, reset, status, result, error };
}
