// Shared across all hook mounts and store actions so any new run or image
// change aborts any previous in-flight run and discards stale responses.
let activeAbortController: AbortController | null = null;
let executionSeq = 0;
// Changes with every new, cleared or pending image, so an upload that is still
// being read can tell that a newer image change has replaced it.
let imageSeq = 0;

export function startPipelineRun(): { controller: AbortController; seq: number } {
  activeAbortController?.abort();
  const controller = new AbortController();
  activeAbortController = controller;
  executionSeq += 1;
  return { controller, seq: executionSeq };
}

export function getCurrentExecutionSeq(): number {
  return executionSeq;
}

export function clearActiveAbortController(controller: AbortController): void {
  if (activeAbortController === controller) {
    activeAbortController = null;
  }
}

export function cancelActivePipelineRun(): void {
  activeAbortController?.abort();
  activeAbortController = null;
  executionSeq += 1;
  imageSeq += 1;
}

export function startImageRead(): number {
  imageSeq += 1;
  return imageSeq;
}

export function getCurrentImageSeq(): number {
  return imageSeq;
}
