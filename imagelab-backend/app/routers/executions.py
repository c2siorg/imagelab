"""Read/delete persisted pipeline execution history."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.database import get_db
from app.models.execution import PipelineExecution

router = APIRouter(prefix="/v1/executions", tags=["executions"])
SessionDep = Annotated[Session, Depends(get_db)]


class ExecutionSummary(BaseModel):
    execution_id: str
    success: bool
    error: str | None
    step: int | None
    error_block_id: str | None
    image_format: str
    duration_ms: float | None
    created_at: datetime


class ExecutionDetail(ExecutionSummary):
    request: dict
    timings: dict | None
    step_results: list[dict] | None


class ExecutionHistoryPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ExecutionSummary]


class ClearExecutionsResponse(BaseModel):
    deleted: int


def _summary(record: PipelineExecution) -> ExecutionSummary:
    return ExecutionSummary(
        execution_id=record.execution_id,
        success=record.success,
        error=record.error,
        step=record.step,
        error_block_id=record.error_block_id,
        image_format=record.image_format,
        duration_ms=record.duration_ms,
        created_at=record.created_at,
    )


@router.get("", response_model=ExecutionHistoryPage)
def list_executions(
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    success: bool | None = None,
):
    """List persisted pipeline execution records, newest first."""
    filters = []
    if success is not None:
        filters.append(PipelineExecution.success == success)

    total_query = select(func.count()).select_from(PipelineExecution)
    history_query = select(PipelineExecution)
    for condition in filters:
        total_query = total_query.where(condition)
        history_query = history_query.where(condition)

    total = session.exec(total_query).one()
    records = session.exec(
        history_query.order_by(PipelineExecution.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return ExecutionHistoryPage(
        total=int(total),
        limit=limit,
        offset=offset,
        items=[_summary(record) for record in records],
    )


@router.get("/{execution_id}", response_model=ExecutionDetail)
def get_execution(execution_id: str, session: SessionDep):
    """Return the stored request, timings and step metadata for one execution."""
    record = session.exec(select(PipelineExecution).where(PipelineExecution.execution_id == execution_id)).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    return ExecutionDetail(
        **_summary(record).model_dump(),
        request=record.request_json,
        timings=record.timings_json,
        step_results=record.step_results_json,
    )


@router.delete("", response_model=ClearExecutionsResponse)
def clear_executions(session: SessionDep, success: bool | None = None):
    """Delete persisted execution history records, optionally filtered by status."""
    stmt = delete(PipelineExecution)
    if success is not None:
        stmt = stmt.where(PipelineExecution.success == success)
    result = session.exec(stmt)
    session.commit()
    return ClearExecutionsResponse(deleted=int(result.rowcount or 0))


@router.delete("/{execution_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_execution(execution_id: str, session: SessionDep):
    """Delete one execution history record."""
    record = session.exec(select(PipelineExecution).where(PipelineExecution.execution_id == execution_id)).first()
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Execution not found")
    session.delete(record)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
