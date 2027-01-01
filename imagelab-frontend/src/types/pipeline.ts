export interface MacroStackFrame {
  id: string;
  name: string;
}

export interface PipelineStep {
  block_id?: string;
  type: string;
  params: Record<string, unknown>;
  macro_stack?: MacroStackFrame[];
}

/** Pipeline steps as stored in the persistence API (`pipeline_json` field). */
export type PersistedPipelineJson = PipelineGraph | { steps: PipelineStep[] };

export interface PipelineRequest {
  image: string;
  image_format: string;
  /** Optional second image, for blocks such as Difference with Second Image. */
  second_image?: string;
  graph?: PipelineGraph;
  /** Legacy API contract for already-saved linear pipelines. */
  pipeline?: PipelineStep[];
}

export interface StepTiming {
  step: number;
  operator_type: string;
  duration_ms: number;
}

export interface PipelineTimings {
  total_ms: number;
  steps: StepTiming[];
}

export interface StepResult {
  index: number;
  block_id?: string | null;
  type: string;
  success: boolean;
  thumbnail?: string | null;
  image_format?: string | null;
  timing_ms?: number | null;
  has_full_image: boolean;
  error?: string | null;
  macro_stack?: MacroStackFrame[];
}

export interface ImageAnalysis {
  width: number;
  height: number;
  channels: number;
  dtype: string;
  min: number;
  max: number;
  mean: number | number[];
  std: number | number[];
}

export interface ImageHistogram {
  bins: number[];
  luminance: number[];
  red?: number[] | null;
  green?: number[] | null;
  blue?: number[] | null;
}

export interface PipelineResponse {
  success: boolean;
  execution_id?: string | null;
  image?: string;
  image_format?: string;
  error?: string;
  step?: number;
  error_block_id?: string | null;
  timings?: PipelineTimings;
  step_results?: StepResult[];
}

export interface StepInspectResponse {
  success: boolean;
  execution_id: string;
  block_id: string;
  index: number;
  type: string;
  image: string;
  image_format: string;
  timing_ms?: number | null;
  analysis: ImageAnalysis;
  histogram: ImageHistogram;
}

export interface ExportPythonRequest {
  graph?: PipelineGraph;
  pipeline?: PipelineStep[];
  pipeline_name?: string;
  input_filename?: string;
  output_filename?: string;
}

export interface ExportPythonResponse {
  success: boolean;
  code: string;
  filename: string;
  unsupported_operators: string[];
}

import type { PipelineGraph } from "./macro";
