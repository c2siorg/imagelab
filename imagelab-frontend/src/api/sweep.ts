import type { PipelineGraph } from "../types/macro";
import { API_URL, formatApiError } from "./client";

/** The backend refuses sweeps with more combinations than this (see #797). */
export const MAX_SWEEP_VARIANTS = 16;

export type SweepValue = number | string;

/** One setting to try, with the values to try it with. */
export interface SweepAxis {
  param: string;
  values: SweepValue[];
}

export interface SweepRequest {
  image: string;
  image_format: string;
  graph: PipelineGraph;
  target_block_id: string;
  axes: SweepAxis[];
  thumbnail_max_size?: number;
}

/** The result for one combination of values: a thumbnail, or the error it caused. */
export interface SweepVariant {
  params: Record<string, SweepValue>;
  image: string | null;
  image_format: string;
  latency_ms: number;
  error: string | null;
}

export interface SweepResponse {
  success: boolean;
  prefix_cached: boolean;
  total_ms: number;
  variants: SweepVariant[];
}

/** Runs the pipeline once per combination of axis values (POST /api/v1/pipeline/sweep). */
export async function runParameterSweep(request: SweepRequest): Promise<SweepResponse> {
  const response = await fetch(`${API_URL}/api/v1/pipeline/sweep`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(
      formatApiError(data?.detail, `Parameter sweep failed with status ${response.status}`),
    );
  }
  return response.json();
}
