import base64
import time
from collections import OrderedDict

import cv2
import numpy as np
from sqlmodel import Session

from app.exceptions import MemoryLimitExceededException, PipelineExecutionError
from app.models.pipeline import PipelineStep
from app.models.stream import StreamFrameRequest, StreamFrameResponse
from app.services.graph_engine import compile_graph
from app.services.pipeline_executor import _execute_step
from app.utils.image import FORMAT_ALIASES, SUPPORTED_FORMATS, decode_base64_image, encode_image_base64

MAX_STREAM_PAYLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per WebSocket frame
MAX_COMPILE_CACHE_ENTRIES = 8


def _strip_data_url_prefix(b64: str) -> str:
    if b64.startswith("data:") and "," in b64:
        return b64.split(",", 1)[1]
    return b64


def _encode_stream_frame(image: np.ndarray, fmt: str, quality: int) -> tuple[str, str]:
    normalized = fmt.lower().strip()
    if normalized not in SUPPORTED_FORMATS:
        normalized = "jpeg"
    out_fmt = FORMAT_ALIASES.get(normalized, normalized)

    if out_fmt == "jpeg":
        encode_target = image
        if image.ndim == 3 and image.shape[2] == 4:
            encode_target = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        success, buf = cv2.imencode(".jpg", encode_target, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not success:
            raise ValueError("Could not encode frame as jpeg")
        return base64.b64encode(buf).decode("utf-8"), "jpeg"

    return encode_image_base64(image, out_fmt), out_fmt


def execute_stream_frame(
    request: StreamFrameRequest,
    session: Session | None = None,
    compile_cache: OrderedDict[tuple[str, int], list[PipelineStep]] | None = None,
) -> StreamFrameResponse:
    """Execute a pipeline or graph on a single video/webcam frame without step-cache overhead."""
    t_start = time.perf_counter()

    def _elapsed_ms() -> float:
        return round((time.perf_counter() - t_start) * 1000.0, 2)

    raw_b64 = _strip_data_url_prefix(request.image.strip())
    if not raw_b64:
        return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error="Empty frame image data.")
    if len(raw_b64) > MAX_STREAM_PAYLOAD_BYTES:
        return StreamFrameResponse(
            success=False,
            latency_ms=_elapsed_ms(),
            error="Frame payload exceeds maximum allowed size.",
        )

    try:
        image = decode_base64_image(raw_b64)
    except Exception as e:
        return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=f"Invalid frame data: {e}")

    steps: list[PipelineStep]
    if request.graph is not None:
        input_channels = 1 if image.ndim == 2 else image.shape[2]
        cache_key = (request.graph.model_dump_json(), input_channels)
        if compile_cache is not None and cache_key in compile_cache:
            compile_cache.move_to_end(cache_key)
            steps = compile_cache[cache_key]
        else:
            try:
                steps = compile_graph(request.graph, session, input_channels)
            except ValueError as e:
                return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=str(e))
            if compile_cache is not None:
                compile_cache[cache_key] = steps
                if len(compile_cache) > MAX_COMPILE_CACHE_ENTRIES:
                    compile_cache.popitem(last=False)
    else:
        steps = request.pipeline or []

    current = image
    for step in steps:
        try:
            current = _execute_step(step, current)
        except PipelineExecutionError as e:
            return StreamFrameResponse(
                success=False,
                latency_ms=_elapsed_ms(),
                error=e.user_friendly_message,
                error_block_id=e.step_id or step.block_id or step.type,
            )
        except (MemoryLimitExceededException, ValueError) as e:
            return StreamFrameResponse(
                success=False,
                latency_ms=_elapsed_ms(),
                error=str(e),
                error_block_id=step.block_id or step.type,
            )
        except Exception as e:
            return StreamFrameResponse(
                success=False,
                latency_ms=_elapsed_ms(),
                error=f"Unexpected error in {step.type}: {e}",
                error_block_id=step.block_id or step.type,
            )

    try:
        encoded, out_fmt = _encode_stream_frame(current, request.image_format, request.quality)
    except Exception as e:
        return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=str(e))

    return StreamFrameResponse(
        success=True,
        image=encoded,
        image_format=out_fmt,
        latency_ms=_elapsed_ms(),
    )
