from pydantic import BaseModel, Field, model_validator

from app.models.graph import PipelineGraph
from app.models.pipeline import PipelineStep


class StreamFrameRequest(BaseModel):
    """Single video/webcam frame execution payload sent over WebSocket."""

    image: str
    image_format: str = "jpeg"
    quality: int = Field(default=75)
    graph: PipelineGraph | None = None
    pipeline: list[PipelineStep] | None = None

    @model_validator(mode="after")
    def validate_and_clamp(self) -> "StreamFrameRequest":
        if self.pipeline is None and self.graph is None:
            raise ValueError("Field 'pipeline' or 'graph' is required.")
        if self.pipeline is None:
            self.pipeline = []
        self.quality = max(10, min(95, int(self.quality)))
        return self


class StreamFrameResponse(BaseModel):
    """Processed frame response returned over WebSocket."""

    success: bool
    image: str | None = None
    image_format: str | None = None
    latency_ms: float = 0.0
    error: str | None = None
    error_block_id: str | None = None
