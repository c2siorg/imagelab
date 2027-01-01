import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.graph import PipelineGraph


class PipelineStep(BaseModel):
    type: str = Field(
        description=(
            "Operator key in '<category>_<operatorname>' format "
            "(e.g. 'imageconversions_grayimage', 'blurring_applyblur')."
        )
    )
    block_id: str | None = Field(
        default=None,
        description="Optional Blockly block ID used to map errors and step inspection results back to the UI.",
    )
    params: dict = Field(
        default_factory=dict,
        description=(
            "Operator-specific parameters as key-value pairs "
            "(keys vary by operator, e.g. {'widthSize': 5, 'heightSize': 5} or {'kernel_size': 3})."
        ),
    )
    branches: dict[str, list["PipelineStep"]] = Field(
        default_factory=dict,
        description="Nested branch steps for branching operators.",
    )
    macro_stack: list[dict[str, str]] = Field(
        default_factory=list,
        description="Call-stack metadata when this step was expanded from a macro.",
    )


class PipelineRequest(BaseModel):
    image: str = Field(description="Raw base64-encoded input image string (without a data URI prefix).")
    image_format: str = Field(
        default="png",
        description="Output image format (e.g. 'png', 'jpeg').",
    )
    second_image: str | None = Field(
        default=None,
        description=(
            "Optional raw base64-encoded second image, for blocks that use two images "
            "(e.g. 'arithmetic_difference'). Decoded with the same checks as 'image'."
        ),
    )
    graph: PipelineGraph | None = Field(
        default=None,
        description="Optional node/edge pipeline graph. Provide either 'graph' or 'pipeline'.",
    )

    pipeline: list[PipelineStep] | None = Field(
        default=None,
        description="Ordered list of pipeline steps to execute sequentially. Provide either 'pipeline' or 'graph'.",
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "image": (
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg=="
                ),
                "image_format": "png",
                "pipeline": [
                    {
                        "type": "imageconversions_grayimage",
                        "block_id": "step_1",
                        "params": {},
                    }
                ],
            }
        }
    )

    @model_validator(mode="after")
    def validate_payload_presence(self):
        # 1. If 'pipeline' key was completely missing and no 'graph' was given, raise ValueError (HTTP 422)
        if self.pipeline is None and self.graph is None:
            raise ValueError("Field 'pipeline' or 'graph' is required.")
        # 2. If 'pipeline' key was explicitly provided as missing/None, initialize to [] for execution
        if self.pipeline is None:
            self.pipeline = []
        return self


class StepTiming(BaseModel):
    step: int
    operator_type: str
    duration_ms: float


class PipelineTimings(BaseModel):
    total_ms: float
    steps: list[StepTiming]


class StepResult(BaseModel):
    index: int
    block_id: str | None = None
    type: str
    success: bool
    thumbnail: str | None = None
    image_format: str | None = None
    timing_ms: float | None = None
    has_full_image: bool = False
    error: str | None = None
    macro_stack: list[dict[str, str]] = Field(default_factory=list)


class ImageAnalysis(BaseModel):
    width: int
    height: int
    channels: int
    dtype: str
    min: float
    max: float
    mean: float | list[float]
    std: float | list[float]


class ImageHistogram(BaseModel):
    bins: list[int]
    luminance: list[int]
    red: list[int] | None = None
    green: list[int] | None = None
    blue: list[int] | None = None


class PipelineResponse(BaseModel):
    success: bool
    execution_id: str | None = None
    image: str | None = None
    image_format: str | None = None
    error: str | None = None
    step: int | None = None
    error_block_id: str | None = None
    timings: PipelineTimings | None = None
    step_results: list[StepResult] = []


class StepInspectResponse(BaseModel):
    success: bool
    execution_id: str
    block_id: str
    index: int
    type: str
    image: str
    image_format: str
    timing_ms: float | None = None
    analysis: ImageAnalysis
    histogram: ImageHistogram


class ExportPythonRequest(BaseModel):
    graph: PipelineGraph | None = None
    pipeline: list[PipelineStep] | None = None
    pipeline_name: str = "ImageLab Pipeline"
    input_filename: str = "input.jpg"
    output_filename: str = "output.jpg"

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "pipeline_name": "ImageLab Pipeline",
                "input_filename": "input.jpg",
                "output_filename": "output.jpg",
                "pipeline": [
                    {
                        "type": "imageconversions_grayimage",
                        "block_id": "step_1",
                        "params": {},
                    }
                ],
            }
        }
    )

    @field_validator("input_filename", mode="before")
    @classmethod
    def sanitize_input_filename(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "input.jpg"
        cleaned = re.sub(r"[\r\n\x00-\x1f\x7f-\x9f]", "", v).strip()
        return cleaned or "input.jpg"

    @field_validator("output_filename", mode="before")
    @classmethod
    def sanitize_output_filename(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "output.jpg"
        cleaned = re.sub(r"[\r\n\x00-\x1f\x7f-\x9f]", "", v).strip()
        return cleaned or "output.jpg"

    @field_validator("pipeline_name", mode="before")
    @classmethod
    def sanitize_pipeline_name(cls, v: Any) -> str:
        if not isinstance(v, str):
            return "ImageLab Pipeline"
        cleaned = re.sub(r"[\r\n\x00-\x1f\x7f-\x9f]", " ", v).strip()
        return cleaned or "ImageLab Pipeline"

    @model_validator(mode="after")
    def validate_payload_presence(self):
        if self.pipeline is None and self.graph is None:
            raise ValueError("Field 'pipeline' or 'graph' is required.")
        if self.pipeline is None:
            self.pipeline = []
        return self


class ExportPythonResponse(BaseModel):
    success: bool
    code: str
    filename: str
    unsupported_operators: list[str] = Field(default_factory=list)
