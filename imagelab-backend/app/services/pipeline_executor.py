import os
import time
import uuid
from contextlib import suppress
from threading import RLock
from urllib.parse import unquote

import cv2
import numpy as np

from app.config import (
    DEFAULT_EXECUTION_CACHE_MAX_BYTES,
    DEFAULT_EXECUTION_CACHE_MAX_PER_RUN_BYTES,
    DEFAULT_EXECUTION_CACHE_MAX_RAW_PER_RUN_BYTES,
    get_settings,
)
from app.exceptions import MemoryLimitExceededException, PipelineExecutionError
from app.models.pipeline import (
    ImageAnalysis,
    ImageHistogram,
    PipelineRequest,
    PipelineResponse,
    PipelineStep,
    PipelineTimings,
    StepResult,
    StepTiming,
)
from app.operators.arithmetic.add_weighted import ArithmeticAddWeighted
from app.operators.registry import get_operator
from app.utils.image import (
    FORMAT_ALIASES,
    MAX_IMAGE_MEMORY_BYTES,
    SUPPORTED_FORMATS,
    decode_base64_image,
    encode_image_base64,
    harmonize_image_channels,
)

NOOP_TYPES = {"basic_readimage", "basic_writeimage", "border_for_all", "border_each_side"}
THUMBNAIL_MAX_SIZE = 128
EXECUTION_CACHE_TTL_SECONDS = 30 * 60
MAX_EXECUTION_CACHE_ENTRIES = 25
DEFAULT_EXECUTION_CACHE_TOTAL_BYTES = DEFAULT_EXECUTION_CACHE_MAX_BYTES
DEFAULT_EXECUTION_CACHE_PER_RUN_BYTES = DEFAULT_EXECUTION_CACHE_MAX_PER_RUN_BYTES
DEFAULT_EXECUTION_CACHE_RAW_PER_RUN_BYTES = DEFAULT_EXECUTION_CACHE_MAX_RAW_PER_RUN_BYTES


def _parse_cache_byte_limit(env_var: str, default: int) -> int:
    raw = os.getenv(env_var)
    if not raw:
        return default
    try:
        val = int(raw.strip())
        return val if val > 0 else default
    except (ValueError, TypeError):
        return default


_settings = get_settings()
MAX_EXECUTION_CACHE_TOTAL_BYTES = _settings.execution_cache_max_bytes
MAX_EXECUTION_CACHE_PER_RUN_BYTES = _settings.execution_cache_max_per_run_bytes
MAX_EXECUTION_CACHE_RAW_PER_RUN_BYTES = _settings.execution_cache_max_raw_per_run_bytes


def check_memory_limit(image: np.ndarray, max_bytes: int = MAX_IMAGE_MEMORY_BYTES) -> None:
    if image is not None and image.nbytes > max_bytes:
        raise MemoryLimitExceededException(
            f"Image memory footprint ({image.nbytes} bytes) exceeds memory limit threshold of {max_bytes} bytes."
        )


_EXECUTION_CACHE: dict[str, dict[str, object]] = {}
_EXECUTION_CACHE_LOCK = RLock()
_ACTIVE_EXECUTIONS: set[str] = set()


def pin_execution(execution_id: str) -> None:
    """Pin an execution to protect its step inspection buffers from cache eviction."""
    with _EXECUTION_CACHE_LOCK:
        _ACTIVE_EXECUTIONS.add(execution_id)


def unpin_execution(execution_id: str) -> None:
    """Unpin an execution, permitting normal LRU eviction when memory limits are reached."""
    with _EXECUTION_CACHE_LOCK:
        _ACTIVE_EXECUTIONS.discard(execution_id)


def is_execution_pinned(execution_id: str) -> bool:
    """Return whether an execution is currently pinned/protected against eviction."""
    with _EXECUTION_CACHE_LOCK:
        return execution_id in _ACTIVE_EXECUTIONS


def _evaluate_condition(image: np.ndarray, params: dict) -> bool:
    metric_name = str(params.get("metric") or params.get("condition_metric") or "mean_brightness").lower()
    comparator = str(params.get("comparator") or params.get("operator") or ">")
    threshold = float(params.get("threshold", 0))

    if metric_name == "width":
        val = float(image.shape[1])
    elif metric_name == "height":
        val = float(image.shape[0])
    else:
        # mean_brightness: cv2.mean on a color image would only give the blue channel here.
        val = float(cv2.mean(harmonize_image_channels(image, 1))[0])

    if comparator == ">":
        return val > threshold
    elif comparator == "<":
        return val < threshold
    elif comparator == "==":
        return abs(val - threshold) < 1e-6
    elif comparator == ">=":
        return val >= threshold
    elif comparator == "<=":
        return val <= threshold
    elif comparator == "!=":
        return abs(val - threshold) >= 1e-6
    return val > threshold


def _run_sub_pipeline(steps: list[PipelineStep | dict], current_image: np.ndarray) -> np.ndarray:
    img = current_image.copy()
    for raw_s in steps:
        if isinstance(raw_s, PipelineStep):
            s = raw_s
        elif isinstance(raw_s, dict):
            s = PipelineStep(
                type=raw_s.get("type", ""),
                block_id=raw_s.get("block_id") or raw_s.get("id"),
                params=raw_s.get("params", {}),
                branches=raw_s.get("branches", {}),
            )
        else:
            continue

        if not s.type:
            continue

        try:
            img = _execute_step(s, img)
        except ValueError as e:
            raise PipelineExecutionError(
                step_id=s.block_id or s.type,
                step_type=s.type,
                user_friendly_message=str(e),
            ) from e
    return img


def _execute_macro_blend(step: PipelineStep, image: np.ndarray) -> np.ndarray:
    branches = dict(step.branches)
    if "op1_branch" in step.params:
        branches["left"] = step.params["op1_branch"]
    if "op2_branch" in step.params:
        branches["right"] = step.params["op2_branch"]

    alpha = float(step.params.get("alpha", 0.5))
    beta = float(step.params.get("beta", 1.0 - alpha))
    img1 = _run_sub_pipeline(branches.get("left", []), image)
    img2 = _run_sub_pipeline(branches.get("right", []), image)
    return ArithmeticAddWeighted({"alpha": alpha, "beta": beta, "image2": img2}).compute(img1)


def _execute_macro_if_else(step: PipelineStep, image: np.ndarray) -> np.ndarray:
    branches = dict(step.branches)
    if "if_branch" in step.params:
        branches["then"] = step.params["if_branch"]
    if "else_branch" in step.params:
        branches["else"] = step.params["else_branch"]

    step_with_branches = step.model_copy(update={"branches": branches})
    cond = _evaluate_condition(image, step_with_branches.params)
    selected = step_with_branches.branches.get("then", []) if cond else step_with_branches.branches.get("else", [])
    return _run_sub_pipeline(selected, image)


def _execute_step(step: PipelineStep, image: np.ndarray) -> np.ndarray:
    """Execute a single pipeline step (macro or operator) on an image array."""
    if step.type in NOOP_TYPES:
        return image
    if step.type == "macro_blend":
        image = _execute_macro_blend(step, image)
    elif step.type == "macro_if_else":
        image = _execute_macro_if_else(step, image)
    else:
        operator_cls = get_operator(step.type)
        if operator_cls is None:
            raise ValueError(f"Unknown operator '{step.type}'")
        image = operator_cls(step.params).compute(image)
    check_memory_limit(image)
    return image


def encode_image_bytes(image: np.ndarray, fmt: str = "png") -> bytes:
    fmt = fmt.lower()
    if fmt not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported image format: {fmt!r}. Supported: {sorted(SUPPORTED_FORMATS)}")
    ext = FORMAT_ALIASES.get(fmt, fmt)
    success, buf = cv2.imencode(f".{ext}", image)
    if not success:
        raise ValueError(f"Could not encode image as {ext}")
    return buf.tobytes()


def decode_image_bytes(image_bytes: bytes) -> np.ndarray | None:
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)


def _get_entry_bytes(entry: dict[str, object] | None) -> tuple[int, int]:
    """Return (total_bytes, raw_bytes) for a cached step dictionary."""
    if not isinstance(entry, dict):
        return 0, 0
    arr = entry.get("image_array")
    if isinstance(arr, np.ndarray):
        return arr.nbytes, arr.nbytes
    b = entry.get("image_bytes")
    if isinstance(b, bytes):
        return len(b), 0
    return 0, 0


def _effective_cache_limits() -> tuple[int, int, int]:
    """Return consistent (total, per_run, raw_per_run) byte limits with total >= per_run >= raw."""
    total = max(0, MAX_EXECUTION_CACHE_TOTAL_BYTES)
    per_run = min(max(0, MAX_EXECUTION_CACHE_PER_RUN_BYTES), total)
    raw_per_run = min(max(0, MAX_EXECUTION_CACHE_RAW_PER_RUN_BYTES), per_run)
    return total, per_run, raw_per_run


def _evict_unpinned_lru_for_budget(delta_bytes: int, total_limit: int) -> bool:
    """Evict expired/unpinned LRU entries under lock until delta_bytes fits within total_limit.

    Must be called with _EXECUTION_CACHE_LOCK held. Returns False without evicting
    any completed entries if pinned runs leave insufficient recoverable budget.
    """
    current_bytes = sum(int(entry.get("byte_size", 0)) for entry in _EXECUTION_CACHE.values())
    deficit = current_bytes + delta_bytes - total_limit
    if deficit <= 0:
        return True

    unpinned_bytes = sum(
        int(entry.get("byte_size", 0)) for k, entry in _EXECUTION_CACHE.items() if k not in _ACTIVE_EXECUTIONS
    )
    if unpinned_bytes < deficit:
        return False

    while current_bytes + delta_bytes > total_limit:
        candidates = [k for k in _EXECUTION_CACHE if k not in _ACTIVE_EXECUTIONS]
        if not candidates:
            return False
        lru_id = min(
            candidates,
            key=lambda key: float(_EXECUTION_CACHE[key].get("last_accessed_at", 0)),
        )
        removed = _EXECUTION_CACHE.pop(lru_id, None)
        if removed:
            current_bytes -= int(removed.get("byte_size", 0))
    return current_bytes + delta_bytes <= total_limit


def _cache_step_output(
    execution_id: str,
    full_images: dict[str, dict[str, object]],
    cache_key: str,
    step_index: int,
    step_type: str,
    image: np.ndarray,
    image_format: str,
    timing_ms: float,
    cached_bytes_current_run: int,
    cached_raw_bytes_current_run: int,
) -> tuple[bool, int, int]:
    """Select Tier 1 (raw) or Tier 2 (compressed) caching while enforcing per-run and global budgets."""
    total_limit, per_run_limit, raw_limit = _effective_cache_limits()
    prev_bytes, prev_raw_bytes = _get_entry_bytes(full_images.get(cache_key))

    base_entry = {
        "index": step_index,
        "block_id": cache_key,
        "type": step_type,
        "image_format": image_format,
        "timing_ms": timing_ms,
    }

    def _try_admit(entry: dict[str, object], cand_bytes: int) -> bool:
        delta_bytes = cand_bytes - cached_bytes_current_run
        with _EXECUTION_CACHE_LOCK:
            if not _evict_unpinned_lru_for_budget(delta_bytes, total_limit):
                return False
            full_images[cache_key] = entry
            if execution_id in _EXECUTION_CACHE:
                _EXECUTION_CACHE[execution_id]["byte_size"] = cand_bytes
            return True

    step_raw_bytes = image.nbytes
    if (
        cached_raw_bytes_current_run - prev_raw_bytes + step_raw_bytes <= raw_limit
        and cached_bytes_current_run - prev_bytes + step_raw_bytes <= per_run_limit
    ):
        cand_raw = cached_raw_bytes_current_run + step_raw_bytes - prev_raw_bytes
        cand_bytes = cached_bytes_current_run + step_raw_bytes - prev_bytes
        if _try_admit({**base_entry, "image_array": image.copy()}, cand_bytes):
            return True, cand_bytes, cand_raw

    # Tier 2 fallback: compress if raw exceeded per-run budget OR failed global admission
    try:
        compressed_b = encode_image_bytes(image, image_format)
        step_compressed_bytes = len(compressed_b)
        if cached_bytes_current_run - prev_bytes + step_compressed_bytes <= per_run_limit:
            cand_raw = cached_raw_bytes_current_run - prev_raw_bytes
            cand_bytes = cached_bytes_current_run + step_compressed_bytes - prev_bytes
            if _try_admit({**base_entry, "image_bytes": compressed_b}, cand_bytes):
                return True, cand_bytes, cand_raw
    except (ValueError, cv2.error):
        pass

    if cache_key in full_images:
        full_images.pop(cache_key, None)
        new_bytes = cached_bytes_current_run - prev_bytes
        new_raw_bytes = cached_raw_bytes_current_run - prev_raw_bytes
        with _EXECUTION_CACHE_LOCK:
            if execution_id in _EXECUTION_CACHE:
                _EXECUTION_CACHE[execution_id]["byte_size"] = new_bytes
        return False, new_bytes, new_raw_bytes

    return False, cached_bytes_current_run, cached_raw_bytes_current_run


def execute_pipeline(request: PipelineRequest, cache_steps: bool = True) -> PipelineResponse:
    t_start_total = time.perf_counter()
    execution_id = uuid.uuid4().hex
    step_timings: list[StepTiming] = []
    step_results: list[StepResult] = []
    full_images: dict[str, dict[str, object]] = {}

    try:
        image = decode_base64_image(request.image)
        check_memory_limit(image)
    except Exception as e:
        if isinstance(e, MemoryLimitExceededException):
            raise
        t_fail = time.perf_counter()
        return PipelineResponse(
            success=False,
            execution_id=execution_id,
            error=f"Failed to decode image: {e}",
            step=0,
            timings=PipelineTimings(total_ms=(t_fail - t_start_total) * 1000, steps=step_timings),
            step_results=step_results,
        )

    cached_bytes_current_run = 0
    cached_raw_bytes_current_run = 0

    if cache_steps:
        pin_execution(execution_id)
        with _EXECUTION_CACHE_LOCK:
            _EXECUTION_CACHE[execution_id] = {
                "created_at": time.time(),
                "last_accessed_at": time.time(),
                "steps": full_images,
                "byte_size": 0,
            }

    try:
        for i, step in enumerate(request.pipeline):
            if step.type in NOOP_TYPES:
                continue

            try:
                t_step_start = time.perf_counter()
                image = _execute_step(step, image)
                t_step_end = time.perf_counter()
                timing_ms = (t_step_end - t_step_start) * 1000
                step_timings.append(StepTiming(step=i + 1, operator_type=step.type, duration_ms=timing_ms))
                thumbnail = encode_thumbnail_base64(image, request.image_format)
                cache_key = step.block_id or str(i + 1)
                can_cache = False
                if cache_steps:
                    had_cached_entry = cache_key in full_images
                    can_cache, cached_bytes_current_run, cached_raw_bytes_current_run = _cache_step_output(
                        execution_id=execution_id,
                        full_images=full_images,
                        cache_key=cache_key,
                        step_index=i + 1,
                        step_type=step.type,
                        image=image,
                        image_format=request.image_format,
                        timing_ms=timing_ms,
                        cached_bytes_current_run=cached_bytes_current_run,
                        cached_raw_bytes_current_run=cached_raw_bytes_current_run,
                    )
                    if had_cached_entry and not can_cache:
                        for prev_result in step_results:
                            if (prev_result.block_id or str(prev_result.index)) == cache_key:
                                prev_result.has_full_image = False

                step_results.append(
                    StepResult(
                        index=i + 1,
                        block_id=step.block_id,
                        type=step.type,
                        success=True,
                        thumbnail=thumbnail,
                        image_format=request.image_format,
                        timing_ms=timing_ms,
                        has_full_image=can_cache,
                        macro_stack=getattr(step, "macro_stack", []),
                    )
                )
            except ValueError as e:
                t_fail = time.perf_counter()
                step_id = step.block_id or str(i + 1)
                error_msg = str(e)
                if error_msg.startswith("Unknown operator"):
                    step_results.append(
                        StepResult(
                            index=i + 1,
                            block_id=step.block_id,
                            type=step.type,
                            success=False,
                            image_format=request.image_format,
                            error=error_msg,
                            macro_stack=getattr(step, "macro_stack", []),
                        )
                    )
                    return PipelineResponse(
                        success=False,
                        execution_id=execution_id,
                        error=f"{error_msg} at step {i + 1}",
                        step=i + 1,
                        error_block_id=step.block_id,
                        timings=PipelineTimings(total_ms=(t_fail - t_start_total) * 1000, steps=step_timings),
                        step_results=step_results,
                    )

                step_results.append(
                    StepResult(
                        index=i + 1,
                        block_id=step.block_id,
                        type=step.type,
                        success=False,
                        image_format=request.image_format,
                        error=error_msg,
                        macro_stack=getattr(step, "macro_stack", []),
                    )
                )
                raise PipelineExecutionError(
                    step_id=step_id,
                    step_type=step.type,
                    user_friendly_message=error_msg,
                    step=i + 1,
                    execution_id=execution_id,
                    step_results=step_results,
                ) from e
            except Exception as e:
                t_fail = time.perf_counter()
                step_results.append(
                    StepResult(
                        index=i + 1,
                        block_id=step.block_id,
                        type=step.type,
                        success=False,
                        image_format=request.image_format,
                        error=f"{type(e).__name__}: {e}",
                        macro_stack=getattr(step, "macro_stack", []),
                    )
                )
                return PipelineResponse(
                    success=False,
                    execution_id=execution_id,
                    error=f"Error in step {i + 1} ({step.type}): {type(e).__name__}: {e}",
                    step=i + 1,
                    error_block_id=step.block_id,
                    timings=PipelineTimings(total_ms=(t_fail - t_start_total) * 1000, steps=step_timings),
                    step_results=step_results,
                )

        try:
            encoded = encode_image_base64(image, request.image_format)
        except Exception as e:
            t_fail = time.perf_counter()
            error_msg = f"Failed to encode result: {type(e).__name__}: {e}"
            return PipelineResponse(
                success=False,
                execution_id=execution_id,
                error=error_msg,
                step=len(request.pipeline),
                timings=PipelineTimings(total_ms=(t_fail - t_start_total) * 1000, steps=step_timings),
                step_results=step_results,
            )

        t_end_total = time.perf_counter()
        return PipelineResponse(
            success=True,
            execution_id=execution_id,
            image=encoded,
            image_format=request.image_format,
            timings=PipelineTimings(total_ms=(t_end_total - t_start_total) * 1000, steps=step_timings),
            step_results=step_results,
        )
    finally:
        if cache_steps:
            unpin_execution(execution_id)
            _store_execution(execution_id, full_images)


def execute_pipeline_array(image: np.ndarray, pipeline: list[PipelineStep]) -> np.ndarray:
    """Run a pipeline directly on an image array without encoding it for transport."""
    check_memory_limit(image)
    for index, step in enumerate(pipeline):
        if step.type in NOOP_TYPES:
            continue

        try:
            image = _execute_step(step, image)
        except ValueError as e:
            raise PipelineExecutionError(
                step_id=step.block_id or str(index + 1),
                step_type=step.type,
                user_friendly_message=str(e),
                step=index + 1,
            ) from e
        except Exception as e:
            raise PipelineExecutionError(
                step_id=step.block_id or str(index + 1),
                step_type=step.type,
                user_friendly_message=f"{type(e).__name__}: {e}",
                step=index + 1,
            ) from e

    return image


def encode_thumbnail_base64(image: np.ndarray, fmt: str = "png") -> str:
    height, width = image.shape[:2]
    largest_side = max(width, height)
    if largest_side <= THUMBNAIL_MAX_SIZE:
        thumbnail = image
    else:
        scale = THUMBNAIL_MAX_SIZE / largest_side
        thumbnail = cv2.resize(
            image,
            (max(1, int(width * scale)), max(1, int(height * scale))),
            interpolation=cv2.INTER_AREA,
        )
    return encode_image_base64(thumbnail, fmt)


def inspect_step(execution_id: str, block_id: str):
    _evict_expired_executions()
    # Decode URL-encoded block_id
    decoded_block_id = unquote(block_id)

    with _EXECUTION_CACHE_LOCK:
        cached = _EXECUTION_CACHE.get(execution_id)
        if not cached:
            return None
        steps = cached["steps"]
        if not isinstance(steps, dict):
            return None

        # Tier 1: Exact match with decoded ID
        step = steps.get(decoded_block_id)

        # Tier 2: Exact match with original ID (if different)
        if step is None and decoded_block_id != block_id:
            step = steps.get(block_id)

        # Tier 3: Fallback to leaf ID (last segment after colon)
        if step is None and ":" in decoded_block_id:
            leaf_id = decoded_block_id.split(":")[-1]
            step = steps.get(leaf_id)

        # Tier 4: Suffix match for namespaced IDs
        if step is None:
            matching_keys = [k for k in steps if k.endswith(f":{decoded_block_id}")]
            if matching_keys:
                last_key = max(
                    matching_keys,
                    key=lambda k: int(steps[k]["index"]) if isinstance(steps[k], dict) and "index" in steps[k] else 0,
                )
                step = steps[last_key]

        if not isinstance(step, dict):
            return None
        cached["last_accessed_at"] = time.time()
    image_format = str(step["image_format"])
    image_array = step.get("image_array")
    if isinstance(image_array, np.ndarray):
        image = image_array
    else:
        image_bytes = step.get("image_bytes")
        if not isinstance(image_bytes, bytes):
            return None
        image = decode_image_bytes(image_bytes)
        if image is None:
            return None

    image_b64 = encode_image_base64(image, image_format)
    if image_format.lower() in ("jpeg", "jpg"):
        with suppress(ValueError, cv2.error):
            image = decode_base64_image(image_b64)

    return {
        "execution_id": execution_id,
        "block_id": block_id,
        "index": int(step["index"]),
        "type": str(step["type"]),
        "image": image_b64,
        "image_format": image_format,
        "timing_ms": step["timing_ms"],
        "analysis": analyze_image(image),
        "histogram": calculate_histogram(image),
    }


def analyze_image(image: np.ndarray) -> ImageAnalysis:
    height, width = image.shape[:2]
    channels = 1 if image.ndim == 2 else image.shape[2]
    mean, stddev = cv2.meanStdDev(image)
    mean_values = [float(v) for v in mean.flatten()]
    std_values = [float(v) for v in stddev.flatten()]
    return ImageAnalysis(
        width=width,
        height=height,
        channels=channels,
        dtype=str(image.dtype),
        min=float(np.min(image)),
        max=float(np.max(image)),
        mean=mean_values[0] if channels == 1 else mean_values[:channels],
        std=std_values[0] if channels == 1 else std_values[:channels],
    )


def _histogram_counts(channel: np.ndarray) -> list[int]:
    normalized = np.clip(channel, 0, 255).astype(np.uint8, copy=False)
    return np.bincount(normalized.ravel(), minlength=256).astype(int).tolist()


def calculate_histogram(image: np.ndarray) -> ImageHistogram:
    bins = list(range(256))
    height, width = image.shape[:2]
    largest_side = max(width, height)
    HISTOGRAM_MAX_SIZE = 2048
    if largest_side > HISTOGRAM_MAX_SIZE:
        scale = HISTOGRAM_MAX_SIZE / largest_side
        image = cv2.resize(
            image,
            (max(1, int(width * scale)), max(1, int(height * scale))),
            interpolation=cv2.INTER_AREA,
        )

    if image.ndim == 2:
        return ImageHistogram(bins=bins, luminance=_histogram_counts(image))

    channels = image.shape[2] if image.ndim == 3 else 1
    if channels < 3:
        luminance_source = image[:, :, 0]
        return ImageHistogram(bins=bins, luminance=_histogram_counts(luminance_source))

    bgr = image[:, :, :3]
    luminance = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8, copy=False), cv2.COLOR_BGR2GRAY)
    return ImageHistogram(
        bins=bins,
        luminance=_histogram_counts(luminance),
        red=_histogram_counts(bgr[:, :, 2]),
        green=_histogram_counts(bgr[:, :, 1]),
        blue=_histogram_counts(bgr[:, :, 0]),
    )


def _calculate_steps_byte_size(steps: dict[str, dict[str, object]]) -> int:
    return sum(_get_entry_bytes(step)[0] for step in steps.values())


def _store_execution(execution_id: str, steps: dict[str, dict[str, object]]) -> None:
    if not steps:
        with _EXECUTION_CACHE_LOCK:
            _EXECUTION_CACHE.pop(execution_id, None)
        return
    total_limit, _, _ = _effective_cache_limits()
    execution_size = _calculate_steps_byte_size(steps)
    if execution_size > total_limit:
        with _EXECUTION_CACHE_LOCK:
            _EXECUTION_CACHE.pop(execution_id, None)
        return
    _evict_expired_executions()
    now = time.time()
    with _EXECUTION_CACHE_LOCK:
        _EXECUTION_CACHE[execution_id] = {
            "created_at": _EXECUTION_CACHE.get(execution_id, {}).get("created_at", now),
            "last_accessed_at": now,
            "steps": steps,
            "byte_size": execution_size,
        }

        # 1. Enforce max entries limit, protecting active/pinned executions from premature eviction
        while len(_EXECUTION_CACHE) > MAX_EXECUTION_CACHE_ENTRIES:
            candidates = [k for k in _EXECUTION_CACHE if k not in _ACTIVE_EXECUTIONS]
            if not candidates:
                break
            least_recently_used_execution_id = min(
                candidates,
                key=lambda key: float(_EXECUTION_CACHE[key].get("last_accessed_at", 0)),
            )
            _EXECUTION_CACHE.pop(least_recently_used_execution_id, None)

        # 2. Enforce total memory byte ceiling, protecting active/pinned executions from premature eviction
        _evict_unpinned_lru_for_budget(0, total_limit)


def _evict_expired_executions() -> None:
    now = time.time()
    with _EXECUTION_CACHE_LOCK:
        expired = [
            execution_id
            for execution_id, entry in _EXECUTION_CACHE.items()
            if execution_id not in _ACTIVE_EXECUTIONS
            and now - float(entry.get("created_at", 0)) > EXECUTION_CACHE_TTL_SECONDS
        ]
        for execution_id in expired:
            _EXECUTION_CACHE.pop(execution_id, None)
