"""Best-effort persistence of pipeline execution history."""

import logging

from sqlmodel import Session

from app.models.execution import PipelineExecution
from app.models.pipeline import PipelineRequest, PipelineResponse

logger = logging.getLogger(__name__)


def _step_result_snapshot(result) -> dict:
    snapshot = result.model_dump(mode="json", exclude={"thumbnail"})
    # Full-resolution step images live in the executor's TTL cache, not in the
    # history table, so a later history lookup must not advertise them as present.
    snapshot["has_full_image"] = False
    return snapshot


def record_pipeline_execution(
    session: Session,
    request: PipelineRequest,
    response: PipelineResponse,
) -> None:
    """Store a metadata-only record of an attempted pipeline execution.

    History is auxiliary: a database or serialization failure must never change
    the outcome of the execution the caller asked for.
    """
    if not response.execution_id:
        return
    # The frontend sends an empty pipeline to convert an upload to PNG, which is not a run
    if request.graph is None and not request.pipeline:
        return

    record = PipelineExecution(
        execution_id=response.execution_id,
        success=response.success,
        error=response.error,
        step=response.step,
        error_block_id=response.error_block_id,
        image_format=request.image_format,
        duration_ms=response.timings.total_ms if response.timings else None,
        request_json=request.model_dump(mode="json", exclude={"image"}),
        timings_json=response.timings.model_dump(mode="json") if response.timings else None,
        step_results_json=[_step_result_snapshot(result) for result in response.step_results],
    )
    try:
        session.add(record)
        session.commit()
    except Exception:
        session.rollback()
        logger.warning("Could not persist execution history for %s", response.execution_id, exc_info=True)
