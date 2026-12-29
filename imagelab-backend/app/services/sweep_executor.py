import itertools
import time

import cv2
import numpy as np
from sqlmodel import Session

from app.exceptions import AppException, PipelineExecutionError
from app.models.sweep import SweepRequest, SweepResponse, SweepVariantResult
from app.services.graph_engine import compile_graph
from app.services.pipeline_executor import NOOP_TYPES, _execute_step, check_memory_limit
from app.utils.image import FORMAT_ALIASES, SUPPORTED_FORMATS, decode_base64_image, encode_image_base64


def encode_sweep_thumbnail(image: np.ndarray, fmt: str = "png", max_size: int = 256) -> str:
    """Resize image proportionally to fit within max_size and encode as base64."""
    h, w = image.shape[:2]
    if max(h, w) > max_size:
        scale = max_size / float(max(h, w))
        new_w = max(1, int(round(w * scale)))
        new_h = max(1, int(round(h * scale)))
        resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
        if image.ndim == 3 and image.shape[2] == 1 and resized.ndim == 2:
            resized = resized[:, :, np.newaxis]
    else:
        resized = image
    return encode_image_base64(resized, fmt)


def execute_sweep(request: SweepRequest, session: Session | None = None) -> SweepResponse:
    """Execute a parameter sweep by caching prefix steps before the target block."""
    total_start = time.perf_counter()

    input_image = decode_base64_image(request.image)
    check_memory_limit(input_image)
    fmt = FORMAT_ALIASES.get(request.image_format.lower(), request.image_format.lower())
    if fmt not in SUPPORTED_FORMATS:
        fmt = "png"

    if request.graph is not None:
        input_channels = input_image.shape[2] if input_image.ndim == 3 else 1
        steps = compile_graph(request.graph, session, input_channels)
    else:
        steps = request.pipeline or []

    target_index = next(
        (idx for idx, step in enumerate(steps) if step.block_id == request.target_block_id),
        None,
    )
    if target_index is None:
        raise ValueError(f"Target block '{request.target_block_id}' not found in pipeline.")

    target_step = steps[target_index]
    if target_step.type in NOOP_TYPES:
        raise ValueError(f"Target block '{request.target_block_id}' ({target_step.type}) cannot be swept.")

    # Execute prefix steps (0 .. target_index - 1) once and cache the intermediate image.
    prefix_image = input_image.copy()
    for idx, step in enumerate(steps[:target_index]):
        if step.type in NOOP_TYPES:
            continue
        try:
            prefix_image = _execute_step(step, prefix_image)
            check_memory_limit(prefix_image)
        except (PipelineExecutionError, AppException, ValueError):
            raise
        except Exception as exc:
            raise PipelineExecutionError(
                step_id=step.block_id or "",
                step_type=step.type,
                user_friendly_message=f"Error in prefix step '{step.type}': {exc}",
                step=idx + 1,
            ) from exc

    suffix_steps = steps[target_index + 1 :]
    param_names = [axis.param for axis in request.axes]
    param_grid = itertools.product(*(axis.values for axis in request.axes))

    variants: list[SweepVariantResult] = []
    for combo in param_grid:
        variant_params = dict(zip(param_names, combo, strict=True))
        variant_start = time.perf_counter()
        try:
            current_image = prefix_image.copy()
            modified_step = target_step.model_copy(update={"params": {**target_step.params, **variant_params}})
            if modified_step.type not in NOOP_TYPES:
                current_image = _execute_step(modified_step, current_image)
                check_memory_limit(current_image)

            for suffix_step in suffix_steps:
                if suffix_step.type in NOOP_TYPES:
                    continue
                current_image = _execute_step(suffix_step, current_image)
                check_memory_limit(current_image)

            encoded_image = encode_sweep_thumbnail(current_image, fmt, request.thumbnail_max_size)
            latency_ms = round((time.perf_counter() - variant_start) * 1000, 2)
            variants.append(
                SweepVariantResult(
                    params=variant_params,
                    image=encoded_image,
                    image_format=fmt,
                    latency_ms=latency_ms,
                    error=None,
                )
            )
        except Exception as exc:
            error_msg = exc.user_friendly_message if isinstance(exc, PipelineExecutionError) else str(exc)
            latency_ms = round((time.perf_counter() - variant_start) * 1000, 2)
            variants.append(
                SweepVariantResult(
                    params=variant_params,
                    image=None,
                    image_format=fmt,
                    latency_ms=latency_ms,
                    error=error_msg,
                )
            )

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)
    return SweepResponse(
        success=True,
        prefix_cached=True,
        total_ms=total_ms,
        variants=variants,
    )
