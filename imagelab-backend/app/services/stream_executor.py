import base64
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from contextlib import contextmanager

import cv2
import numpy as np
from sqlmodel import Session

from app.database import get_db
from app.exceptions import MemoryLimitExceededException, PipelineExecutionError
from app.models.pipeline import PipelineStep
from app.models.stream import StreamFrameRequest, StreamFrameResponse
from app.services.graph_engine import compile_graph
from app.services.pipeline_executor import check_memory_limit, execute_pipeline_array
from app.utils.image import FORMAT_ALIASES, SUPPORTED_FORMATS, decode_base64_image, encode_image_base64

logger = logging.getLogger(__name__)

MAX_STREAM_PAYLOAD_BYTES = 10 * 1024 * 1024  # 10 MB per WebSocket frame
MAX_COMPILE_CACHE_ENTRIES = 8


def _strip_data_url_prefix(b64: str) -> str:
    if b64.startswith("data:") and "," in b64:
        return b64.split(",", 1)[1]
    return b64


def _encode_stream_frame(image: np.ndarray, fmt: str, quality: int) -> tuple[str, str]:
    normalized = fmt.lower().strip()
    if normalized not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported image format: '{fmt}'.")
    out_fmt = FORMAT_ALIASES.get(normalized, normalized)

    if out_fmt == "jpeg":
        encode_target = image
        if image.ndim == 3 and image.shape[2] == 4:
            encode_target = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        success, buf = cv2.imencode(".jpg", encode_target, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not success:
            raise ValueError("Could not encode frame as jpeg")
        return base64.b64encode(buf).decode("utf-8"), "jpeg"

    if out_fmt == "webp":
        success, buf = cv2.imencode(".webp", image, [int(cv2.IMWRITE_WEBP_QUALITY), quality])
        if not success:
            raise ValueError("Could not encode frame as webp")
        return base64.b64encode(buf).decode("utf-8"), "webp"

    return encode_image_base64(image, out_fmt), out_fmt


@contextmanager
def _short_lived_session(session_factory: Callable = get_db):
    """Open a short-lived DB session for graph compilation and close it immediately."""
    result = session_factory()
    if hasattr(result, "__next__"):
        try:
            yield next(result)
        finally:
            result.close()
    else:
        yield result


def execute_stream_frame(
    request: StreamFrameRequest,
    session: Session | None = None,
    compile_cache: OrderedDict[tuple[str, int], list[PipelineStep]] | None = None,
    session_factory: Callable = get_db,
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
        check_memory_limit(image)
    except MemoryLimitExceededException as e:
        return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=str(e))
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
                if session is not None:
                    steps = compile_graph(request.graph, session, input_channels)
                else:
                    with _short_lived_session(session_factory) as db_session:
                        steps = compile_graph(request.graph, db_session, input_channels)
            except ValueError as e:
                return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=str(e))
            except Exception:
                logger.exception("Failed to compile pipeline graph during stream")
                return StreamFrameResponse(
                    success=False,
                    latency_ms=_elapsed_ms(),
                    error="Failed to compile pipeline graph.",
                )
            if compile_cache is not None:
                compile_cache[cache_key] = steps
                if len(compile_cache) > MAX_COMPILE_CACHE_ENTRIES:
                    compile_cache.popitem(last=False)
    else:
        steps = request.pipeline or []

    try:
        current = execute_pipeline_array(image, steps)
    except PipelineExecutionError as e:
        return StreamFrameResponse(
            success=False,
            latency_ms=_elapsed_ms(),
            error=e.user_friendly_message,
            error_block_id=e.step_id,
        )
    except MemoryLimitExceededException as e:
        return StreamFrameResponse(success=False, latency_ms=_elapsed_ms(), error=str(e))
    except Exception:
        logger.exception("Unexpected error while executing stream pipeline")
        return StreamFrameResponse(
            success=False,
            latency_ms=_elapsed_ms(),
            error="Unexpected error while executing pipeline.",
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
