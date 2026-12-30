import type {
  ExportPythonRequest,
  ExportPythonResponse,
  PipelineRequest,
  PipelineResponse,
  StepInspectResponse,
} from "../types/pipeline";
import { API_URL } from "./client";

export interface PipelineExecutionError {
  step_id: string;
  step_type: string;
  message: string;
}

export class PipelineApiError extends Error {
  public readonly detail: PipelineExecutionError;
  constructor(detail: PipelineExecutionError) {
    super(detail.message);
    this.name = "PipelineApiError";
    this.detail = detail;
  }
}

function isPipelineExecutionError(data: unknown): data is PipelineExecutionError {
  if (typeof data !== "object" || data === null) return false;
  const candidate = data as Record<string, unknown>;
  return typeof candidate.step_type === "string" && typeof candidate.message === "string";
}

export async function executePipeline(
  request: PipelineRequest,
  signal?: AbortSignal,
): Promise<PipelineResponse> {
  const response = await fetch(`${API_URL}/api/v1/pipeline/executions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!response.ok) {
    if (response.status === 400) {
      const errorData = await response.json().catch(() => null);
      if (isPipelineExecutionError(errorData)) {
        throw new PipelineApiError(errorData);
      }
      // Validation failures (e.g. a channel type mismatch) come back as a
      // PipelineResponse-shaped body with the message in `error`.
      const message =
        typeof errorData?.error === "string" && errorData.error
          ? errorData.error
          : `Pipeline execution failed with status ${response.status}`;
      throw new Error(message);
    }
    throw new Error(`Pipeline execution failed with status ${response.status}`);
  }
  return response.json();
}

export async function inspectPipelineStep(
  executionId: string,
  blockId: string,
): Promise<StepInspectResponse> {
  const params = new URLSearchParams({ block_id: encodeURIComponent(blockId) });
  const response = await fetch(
    `${API_URL}/api/v1/pipeline/executions/${encodeURIComponent(executionId)}/steps/inspect?${params.toString()}`,
  );
  if (!response.ok) {
    throw new Error(`Step inspection failed with status ${response.status}`);
  }
  return response.json();
}

export async function exportPipelineAsPython(
  request: ExportPythonRequest,
): Promise<ExportPythonResponse> {
  const response = await fetch(`${API_URL}/api/v1/pipeline/export-python`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Exporting pipeline as Python failed (${response.status}): ${errorText}`);
  }
  return response.json();
}

export interface ExecutionSummary {
  execution_id: string;
  success: boolean;
  error: string | null;
  step: number | null;
  error_block_id: string | null;
  image_format: string;
  duration_ms: number | null;
  created_at: string;
}

export interface ExecutionHistoryPage {
  total: number;
  limit: number;
  offset: number;
  items: ExecutionSummary[];
}

export async function fetchExecutionHistory(
  params: { limit?: number; offset?: number; success?: boolean | null } = {},
  signal?: AbortSignal,
): Promise<ExecutionHistoryPage> {
  const query = new URLSearchParams();
  if (params.limit !== undefined) query.set("limit", String(params.limit));
  if (params.offset !== undefined) query.set("offset", String(params.offset));
  if (params.success !== undefined && params.success !== null) {
    query.set("success", String(params.success));
  }
  const qs = query.toString();
  const url = `${API_URL}/api/v1/executions${qs ? `?${qs}` : ""}`;
  const response = await fetch(url, { signal });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Fetching execution history failed (${response.status}): ${errorText}`);
  }
  return response.json();
}

export interface ExecutionDetail extends ExecutionSummary {
  request: Record<string, unknown>;
  timings: {
    total_ms?: number;
    steps?: Array<{ step: number; operator_type: string; duration_ms: number }>;
  } | null;
  step_results: Array<Record<string, unknown>> | null;
}

export interface ClearExecutionsResponse {
  deleted: number;
}

export async function fetchExecutionDetail(
  executionId: string,
  signal?: AbortSignal,
): Promise<ExecutionDetail> {
  const response = await fetch(`${API_URL}/api/v1/executions/${encodeURIComponent(executionId)}`, {
    signal,
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Fetching execution detail failed (${response.status}): ${errorText}`);
  }
  return response.json();
}

export async function clearExecutionHistory(
  success?: boolean | null,
): Promise<ClearExecutionsResponse> {
  const query = new URLSearchParams();
  if (success !== undefined && success !== null) {
    query.set("success", String(success));
  }
  const qs = query.toString();
  const url = `${API_URL}/api/v1/executions${qs ? `?${qs}` : ""}`;
  const response = await fetch(url, { method: "DELETE" });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Clearing execution history failed (${response.status}): ${errorText}`);
  }
  return response.json();
}

export async function deleteExecutionRecord(executionId: string): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/executions/${encodeURIComponent(executionId)}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Deleting execution failed (${response.status}): ${errorText}`);
  }
}
