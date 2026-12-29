import math
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.pipeline import PipelineGraph, PipelineStep

MAX_SWEEP_VARIANTS = 16
MIN_THUMBNAIL_SIZE = 64
MAX_THUMBNAIL_SIZE = 512


class SweepAxis(BaseModel):
    """Single parameter axis for a pipeline sweep."""

    param: str = Field(min_length=1)
    values: list[Any] = Field(min_length=1)


class SweepRequest(BaseModel):
    """Request payload for running a parameter sweep on a target pipeline block."""

    image: str
    image_format: str = "png"
    graph: PipelineGraph | None = None
    pipeline: list[PipelineStep] | None = None
    target_block_id: str = Field(min_length=1)
    axes: list[SweepAxis] = Field(min_length=1, max_length=2)
    thumbnail_max_size: int = 256

    @field_validator("thumbnail_max_size")
    @classmethod
    def clamp_thumbnail_max_size(cls, value: int) -> int:
        """Clamp thumbnail_max_size to [64, 512]."""
        return max(MIN_THUMBNAIL_SIZE, min(MAX_THUMBNAIL_SIZE, value))

    @model_validator(mode="after")
    def validate_sweep_request(self) -> "SweepRequest":
        """Ensure pipeline/graph is provided, axes are distinct, and grid size <= 16."""
        if self.pipeline is None and self.graph is None:
            raise ValueError("Either 'pipeline' or 'graph' must be provided.")
        if len({axis.param for axis in self.axes}) != len(self.axes):
            raise ValueError("Sweep axes must specify distinct parameter names.")
        total_variants = math.prod(len(axis.values) for axis in self.axes)
        if total_variants > MAX_SWEEP_VARIANTS:
            raise ValueError(f"Total parameter sweep variants ({total_variants}) must not exceed {MAX_SWEEP_VARIANTS}.")
        return self


class SweepVariantResult(BaseModel):
    """Execution result for a single parameter combination in a sweep."""

    params: dict[str, Any]
    image: str | None = None
    image_format: str = "png"
    latency_ms: float
    error: str | None = None


class SweepResponse(BaseModel):
    """Response payload containing all parameter sweep variant results."""

    success: bool = True
    prefix_cached: bool = True
    total_ms: float
    variants: list[SweepVariantResult]
