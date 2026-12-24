import uuid
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy import Column
from sqlmodel import Field, SQLModel

# Timestamps are stored as timezone-aware values so they mean the same instant
# whatever the database server's timezone is.
TIMESTAMP_TZ = sa.DateTime(timezone=True)


class PipelineExecution(SQLModel, table=True):
    """Persisted summary of one pipeline execution.

    The raw input/output images are intentionally not stored: they can be large
    and are available from the execution responses instead. The submitted
    graph or legacy step list is stored so a run can still be understood after
    the in-memory step cache has expired.
    """

    __tablename__ = "pipeline_execution"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True, index=True)
    execution_id: str = Field(index=True, unique=True)
    success: bool
    error: str | None = Field(default=None, sa_column=Column(sa.Text, nullable=True))
    step: int | None = None
    error_block_id: str | None = None
    image_format: str
    duration_ms: float | None = None
    request_json: dict[str, Any] = Field(default_factory=dict, sa_column=Column(sa.JSON, nullable=False))
    timings_json: dict[str, Any] | None = Field(default=None, sa_column=Column(sa.JSON, nullable=True))
    step_results_json: list[dict[str, Any]] | None = Field(default=None, sa_column=Column(sa.JSON, nullable=True))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), sa_type=TIMESTAMP_TZ)
