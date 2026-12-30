import asyncio
import base64
import contextlib
import copy
import csv
import json
import logging
import math
import os
import shutil
import time
import weakref
import zipfile
from collections.abc import Callable

import cv2
import numpy as np
from sqlmodel import Session

from app.database import engine
from app.exceptions import PipelineExecutionError
from app.models.graph import PipelineGraph
from app.models.pipeline import PipelineRequest, PipelineStep
from app.services.graph_engine import compile_graph
from app.services.pipeline_executor import check_memory_limit, execute_pipeline, execute_pipeline_array
from app.utils.image import FORMAT_ALIASES

logger = logging.getLogger(__name__)


JOBS_DIR = os.path.abspath("jobs")
MAX_WORKERS = min(8, os.cpu_count() or 1)


class _UnboundSemaphore(asyncio.Semaphore):
    """``asyncio.Semaphore`` remembers the loop it first waits on.

    That reference is what leaked the loop: the semaphore is stored in a ``WeakKeyDictionary`` keyed by
    loop, but a strong reference from the value keeps the loop alive and the entry with it. Looking the
    loop up on demand keeps the semaphore from holding on to it.
    """

    def _get_loop(self) -> asyncio.AbstractEventLoop:
        return asyncio.get_running_loop()


class LoopBoundSemaphore:
    """Semaphore that creates one ``asyncio.Semaphore`` per running event loop.

    ``asyncio`` primitives bind to the loop that first waits on them, so a semaphore created at import time
    raises "bound to a different event loop" as soon as a second loop waits on it. That happens whenever the
    application runs more than once in the same process, and under pytest-asyncio, which runs every test in
    a fresh loop.
    """

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._semaphores: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
            weakref.WeakKeyDictionary()
        )

    def _semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        semaphore = self._semaphores.get(loop)
        if semaphore is None:
            semaphore = _UnboundSemaphore(self._limit)
            self._semaphores[loop] = semaphore
        return semaphore

    async def acquire(self) -> None:
        await self._semaphore().acquire()

    def release(self) -> None:
        self._semaphore().release()

    async def __aenter__(self) -> None:
        await self.acquire()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.release()


semaphore = LoopBoundSemaphore(MAX_WORKERS)
video_semaphore = LoopBoundSemaphore(1)
VIDEO_EXTENSIONS = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm"}
MAX_VIDEO_UPLOAD_BYTES = 500 * 1024 * 1024
MAX_BATCH_UPLOAD_BYTES = 1024 * 1024 * 1024
MAX_VIDEO_DURATION_SECONDS = 10 * 60
MAX_VIDEO_FRAMES = 18_000
CANCEL_MARKER_NAME = "cancel.requested"


class BatchJobCancelled(Exception):
    """Internal signal used to stop a running batch job at a safe checkpoint."""


def _cancelled_result(filename: str) -> dict:
    return {
        "filename": filename,
        "success": False,
        "output_filename": None,
        "error": "Cancelled",
        "cancelled": True,
    }


def _cancel_marker_path(job_id: str) -> str:
    return os.path.join(JOBS_DIR, job_id, CANCEL_MARKER_NAME)


def is_cancel_requested(job_id: str) -> bool:
    """Return True once cancellation has been requested for this job."""
    return os.path.exists(_cancel_marker_path(job_id))


def request_batch_cancellation(job_id: str) -> None:
    """Request cooperative cancellation; running workers notice the marker."""
    with open(_cancel_marker_path(job_id), "w", encoding="utf-8") as marker:
        marker.write("cancelled\n")


@contextlib.asynccontextmanager
async def _acquire_batch_slot(slot: asyncio.Semaphore | LoopBoundSemaphore, job_id: str):
    """Acquire a shared batch slot while polling for cancellation.

    A queued file must not wait behind a long-running file from another job
    forever: cancellation should be noticed even if every slot is occupied.
    """
    if not hasattr(slot, "acquire") or not hasattr(slot, "release"):
        # Tests and custom callers may provide a plain async context manager.
        async with slot:
            yield True
        return

    acquired = False
    while not acquired and not is_cancel_requested(job_id):
        try:
            await asyncio.wait_for(slot.acquire(), timeout=0.1)
            acquired = True
        except TimeoutError:
            continue
    try:
        yield acquired
    finally:
        if acquired:
            slot.release()


def is_video_filename(filename: str) -> bool:
    return os.path.splitext(filename)[1].lower() in VIDEO_EXTENSIONS


def _compile_batch_pipeline(graph: PipelineGraph, input_channels: int) -> list[PipelineStep]:
    if not graph.nodes:
        return []
    with Session(engine) as session:
        return compile_graph(graph, session=session, input_channels=input_channels)


def _writer_frame(image: np.ndarray) -> np.ndarray:
    if image.dtype != np.uint8:
        raise ValueError(f"MP4 output requires 8-bit frames; pipeline returned {image.dtype}.")
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.ndim == 3 and image.shape[2] == 1:
        image = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
    elif image.ndim == 3 and image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    elif image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("MP4 output requires grayscale, BGR, or BGRA frames.")
    return np.ascontiguousarray(image)


def _verify_mp4(path: str, width: int, height: int, expected_frames: int, expected_fps: float) -> None:
    capture = cv2.VideoCapture(path)
    if not capture.isOpened():
        capture.release()
        raise ValueError("OpenCV could not reopen the generated MP4; video encoding failed.")

    actual_fps = float(capture.get(cv2.CAP_PROP_FPS))
    if not math.isfinite(actual_fps) or not math.isclose(actual_fps, expected_fps, rel_tol=1e-3):
        capture.release()
        raise ValueError(f"MP4 writer changed the frame rate to {actual_fps}; expected {expected_fps}.")

    decoded_frames = 0
    try:
        while True:
            success, frame = capture.read()
            if not success:
                break
            if frame.shape[1] != width or frame.shape[0] != height:
                raise ValueError(
                    f"MP4 writer changed frame dimensions to {frame.shape[1]}x{frame.shape[0]}; "
                    f"expected {width}x{height}."
                )
            decoded_frames += 1
    finally:
        capture.release()

    if decoded_frames != expected_frames:
        raise ValueError(f"MP4 verification decoded {decoded_frames} of {expected_frames} written frames.")


def _process_video_file(
    job_id: str,
    filename: str,
    graph: PipelineGraph,
    progress_callback: Callable[[int, int | None], None],
    cancel_check: Callable[[], bool] | None = None,
) -> str:
    input_path = os.path.join(JOBS_DIR, job_id, "inputs", filename)
    base_name = os.path.splitext(filename)[0]
    output_filename = f"{base_name}_processed.mp4"
    outputs_dir = os.path.join(JOBS_DIR, job_id, "outputs")
    os.makedirs(outputs_dir, exist_ok=True)
    output_path = os.path.join(outputs_dir, output_filename)
    temp_path = os.path.join(outputs_dir, f".{base_name}_processed.tmp.mp4")

    capture = cv2.VideoCapture(input_path)
    if not capture.isOpened():
        capture.release()
        raise ValueError(f"Could not open video {filename}; the file may be unreadable or unsupported.")

    fps = float(capture.get(cv2.CAP_PROP_FPS))
    if not math.isfinite(fps) or fps <= 0:
        capture.release()
        raise ValueError(f"Could not determine a valid frame rate for video {filename}.")

    raw_frame_count = float(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    total_frames_estimate = (
        int(round(raw_frame_count)) if math.isfinite(raw_frame_count) and raw_frame_count > 0 else None
    )
    if total_frames_estimate is not None and total_frames_estimate > MAX_VIDEO_FRAMES:
        capture.release()
        raise ValueError(f"Video exceeds the maximum allowed frame count of {MAX_VIDEO_FRAMES}.")
    if total_frames_estimate is not None and total_frames_estimate / fps > MAX_VIDEO_DURATION_SECONDS:
        capture.release()
        raise ValueError(f"Video exceeds the maximum allowed duration of {MAX_VIDEO_DURATION_SECONDS} seconds.")
    writer = None
    frame_count = 0
    output_width = None
    output_height = None
    processed_size = None

    try:
        success, frame = capture.read()
        if not success:
            raise ValueError(f"Video {filename} contains no decodable frames.")

        pipeline = _compile_batch_pipeline(graph, 1 if frame.ndim == 2 else frame.shape[2])
        progress_callback(0, total_frames_estimate)
        while success:
            if cancel_check is not None and cancel_check():
                raise BatchJobCancelled()
            if frame_count >= MAX_VIDEO_FRAMES:
                raise ValueError(f"Video exceeds the maximum allowed frame count of {MAX_VIDEO_FRAMES}.")
            if (frame_count + 1) / fps > MAX_VIDEO_DURATION_SECONDS:
                raise ValueError(f"Video exceeds the maximum allowed duration of {MAX_VIDEO_DURATION_SECONDS} seconds.")
            check_memory_limit(frame)
            try:
                processed_image = execute_pipeline_array(frame, pipeline)
            except Exception as e:
                raise ValueError(f"Frame {frame_count + 1}: {e}") from e
            output_frame = _writer_frame(processed_image)
            frame_height, frame_width = output_frame.shape[:2]
            if processed_size is None:
                processed_size = (frame_width, frame_height)
            elif (frame_width, frame_height) != processed_size:
                raise ValueError(
                    f"Processed frame dimensions changed at frame {frame_count + 1}: "
                    f"expected {processed_size[0]}x{processed_size[1]}, got {frame_width}x{frame_height}."
                )

            # MP4 encoders may truncate odd dimensions. Preserve all pixels by padding the edges.
            if frame_width % 2 or frame_height % 2:
                output_frame = cv2.copyMakeBorder(
                    output_frame, 0, frame_height % 2, 0, frame_width % 2, cv2.BORDER_REPLICATE
                )
            check_memory_limit(output_frame)
            frame_height, frame_width = output_frame.shape[:2]
            if writer is None:
                output_width, output_height = frame_width, frame_height
                writer = cv2.VideoWriter(
                    temp_path,
                    cv2.VideoWriter_fourcc(*"mp4v"),
                    fps,
                    (output_width, output_height),
                )
                if not writer.isOpened():
                    writer.release()
                    writer = None
                    raise ValueError(
                        "OpenCV could not open an MP4 writer with the mp4v codec; "
                        "this installation may not support MP4 encoding."
                    )
            writer.write(output_frame)
            frame_count += 1
            report_interval = max(1, round(fps / 2))
            if frame_count == 1 or frame_count % report_interval == 0:
                progress_callback(frame_count, total_frames_estimate)
            del output_frame, processed_image
            success, frame = capture.read()

        if writer is None or frame_count == 0:
            raise ValueError(f"Video {filename} contains no decodable frames.")

        if total_frames_estimate is not None and total_frames_estimate > 0:
            min_expected = max(1, int(total_frames_estimate * 0.9))
            if frame_count < min_expected and (total_frames_estimate - frame_count) > 2:
                raise ValueError(
                    f"Video {filename} appears truncated or corrupted: "
                    f"decoded only {frame_count} of approximately {total_frames_estimate} frames."
                )
            elif frame_count < total_frames_estimate:
                logger.warning(
                    "Video %s: decoded %d frames, metadata estimated %d.",
                    filename,
                    frame_count,
                    total_frames_estimate,
                )
    except Exception:
        if writer is not None:
            writer.release()
            writer = None
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise
    finally:
        capture.release()
        if writer is not None:
            writer.release()

    try:
        _verify_mp4(temp_path, output_width, output_height, frame_count, fps)
        os.replace(temp_path, output_path)
    except Exception:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise
    return output_filename


async def process_single_video(
    job_id: str, filename: str, graph: PipelineGraph, progress_callback: Callable[[int, int | None], None]
) -> dict:
    async with _acquire_batch_slot(video_semaphore, job_id) as video_slot:
        if not video_slot or is_cancel_requested(job_id):
            return _cancelled_result(filename)
        async with _acquire_batch_slot(semaphore, job_id) as image_slot:
            if not image_slot or is_cancel_requested(job_id):
                return _cancelled_result(filename)
            try:
                progress_callback(0, None)
                output_filename = await asyncio.to_thread(
                    _process_video_file,
                    job_id,
                    filename,
                    graph,
                    progress_callback,
                    lambda: is_cancel_requested(job_id),
                )
                return {"filename": filename, "success": True, "output_filename": output_filename, "error": None}
            except BatchJobCancelled:
                return _cancelled_result(filename)
            except Exception as e:
                logger.exception("Error processing video %s in job %s", filename, job_id)
                return {"filename": filename, "success": False, "output_filename": None, "error": str(e)}


BATCH_JOB_TTL_SECONDS = int(os.getenv("BATCH_JOB_TTL_SECONDS", str(2 * 3600)))  # 2 hours default


def cleanup_expired_batch_jobs(max_age_seconds: int = BATCH_JOB_TTL_SECONDS, jobs_dir: str = JOBS_DIR) -> int:
    """Evict expired batch job directories from disk.

    Removes any job directory whose created_at timestamp or filesystem mtime
    exceeds max_age_seconds. Returns the count of removed directories.
    """
    if not os.path.exists(jobs_dir):
        return 0

    now = time.time()
    removed_count = 0

    try:
        entries = os.listdir(jobs_dir)
    except OSError as err:
        logger.warning(f"Could not list batch jobs directory '{jobs_dir}': {err}")
        return 0

    for entry in entries:
        job_dir = os.path.join(jobs_dir, entry)
        if not os.path.isdir(job_dir):
            continue

        job_age = None
        summary_path = os.path.join(job_dir, "summary.json")
        if os.path.exists(summary_path):
            try:
                with open(summary_path, encoding="utf-8") as f:
                    data = json.load(f)
                    created_at = data.get("created_at")
                    if isinstance(created_at, (int, float)):
                        job_age = now - created_at
            except Exception:
                pass

        if job_age is None:
            try:
                job_age = now - os.path.getmtime(job_dir)
            except OSError:
                continue

        if job_age > max_age_seconds:
            try:
                shutil.rmtree(job_dir, ignore_errors=True)
                removed_count += 1
                logger.info(f"Evicted expired batch job directory '{entry}' (age: {job_age:.1f}s)")
            except Exception as err:
                logger.warning(f"Failed to evict batch job directory '{entry}': {err}")

    return removed_count


def write_summary_atomic(job_id: str, summary_data: dict):
    job_dir = os.path.join(JOBS_DIR, job_id)
    os.makedirs(job_dir, exist_ok=True)
    temp_path = os.path.join(job_dir, "summary.json.tmp")
    target_path = os.path.join(job_dir, "summary.json")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2)
    os.replace(temp_path, target_path)


async def process_single_image(job_id: str, filename: str, graph: PipelineGraph, image_format: str) -> dict:
    async with _acquire_batch_slot(semaphore, job_id) as acquired:
        if not acquired or is_cancel_requested(job_id):
            return _cancelled_result(filename)
        try:

            def read_and_execute():
                input_path = os.path.join(JOBS_DIR, job_id, "inputs", filename)
                with open(input_path, "rb") as f:
                    image_bytes = f.read()

                image_b64 = base64.b64encode(image_bytes).decode("utf-8")

                from app.services.graph_engine import _coerce_graph
                from app.utils.image import decode_base64_image

                image = decode_base64_image(image_b64)
                input_channels = 1 if image.ndim == 2 else image.shape[2]
                with Session(engine) as session:
                    # Handle both PipelineGraph and list (empty pipeline) cases
                    if isinstance(graph, PipelineGraph):
                        graph_dict = {
                            "nodes": [node.model_dump() for node in graph.nodes],
                            "edges": [edge.model_dump() for edge in graph.edges],
                        }
                        coerced_graph = _coerce_graph(graph_dict)
                        plan = compile_graph(coerced_graph, session, input_channels, [])
                    else:
                        # Empty pipeline case
                        plan = []
                req = PipelineRequest(image=image_b64, image_format=image_format, pipeline=plan)
                return execute_pipeline(req)

            response = await asyncio.to_thread(read_and_execute)

            if response.success and response.image:

                def save_output():
                    base_name, _ = os.path.splitext(filename)
                    out_ext = image_format.lower()
                    out_ext = FORMAT_ALIASES.get(out_ext, out_ext)

                    out_filename = f"{base_name}_processed.{out_ext}"
                    out_path = os.path.join(JOBS_DIR, job_id, "outputs", out_filename)
                    os.makedirs(os.path.dirname(out_path), exist_ok=True)

                    img_data = base64.b64decode(response.image)
                    with open(out_path, "wb") as f:
                        f.write(img_data)
                    return out_filename

                out_filename = await asyncio.to_thread(save_output)
                return {"filename": filename, "success": True, "output_filename": out_filename, "error": None}
            else:
                return {
                    "filename": filename,
                    "success": False,
                    "output_filename": None,
                    "error": response.error or "Unknown pipeline execution error",
                }
        except PipelineExecutionError as e:
            return {
                "filename": filename,
                "success": False,
                "output_filename": None,
                "error": e.user_friendly_message,
            }
        except Exception as e:
            logger.exception(f"Error processing image {filename} in job {job_id}")
            return {
                "filename": filename,
                "success": False,
                "output_filename": None,
                "error": f"Unexpected error: {e}",
            }


async def run_batch_job(job_id: str, filenames: list[str], graph: PipelineGraph, image_format: str):
    t_start = time.time()
    summary = {
        "job_id": job_id,
        "status": "processing",
        "total_files": len(filenames),
        "processed_files": 0,
        "success_count": 0,
        "failure_count": 0,
        "created_at": t_start,
        "updated_at": t_start,
        "duration_seconds": 0.0,
        "results": [],
        "current_filename": None,
        "current_frame": 0,
        "total_frames_estimate": None,
    }
    progress_queue: asyncio.Queue[tuple[str, int, int | None] | None] = asyncio.Queue(maxsize=1)
    summary_write_lock = asyncio.Lock()
    loop = asyncio.get_running_loop()

    completed_filenames: set[str] = set()

    async def persist_summary():
        async with summary_write_lock:
            await asyncio.to_thread(write_summary_atomic, job_id, copy.deepcopy(summary))

    async def persist_progress():
        while True:
            try:
                progress = await progress_queue.get()
                if progress is None:
                    return
                filename, current_frame, total_frames_estimate = progress
                if filename in completed_filenames:
                    continue
                summary["current_filename"] = filename
                summary["current_frame"] = current_frame
                summary["total_frames_estimate"] = total_frames_estimate
                summary["updated_at"] = time.time()
                summary["duration_seconds"] = summary["updated_at"] - t_start
                await persist_summary()
            except asyncio.CancelledError:
                break
            except Exception as err:
                logger.warning("Error persisting batch progress for %s: %s", job_id, err)

    def write_progress(filename: str, current_frame: int, total_frames_estimate: int | None):
        def enqueue_latest():
            if progress_queue.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    progress_queue.get_nowait()
            progress_queue.put_nowait((filename, current_frame, total_frames_estimate))

        loop.call_soon_threadsafe(enqueue_latest)

    await persist_summary()
    progress_task = asyncio.create_task(persist_progress())

    tasks = [
        process_single_video(
            job_id,
            fname,
            graph,
            lambda frame, estimate, filename=fname: write_progress(filename, frame, estimate),
        )
        if is_video_filename(fname)
        else process_single_image(job_id, fname, graph, image_format)
        for fname in filenames
    ]
    success_count = 0
    failure_count = 0
    cancelled_count = 0
    results = []

    try:
        for future in asyncio.as_completed(tasks):
            res = await future
            if res.get("cancelled"):
                cancelled_count += 1
                if summary["current_filename"] == res["filename"]:
                    summary["current_filename"] = None
                    summary["current_frame"] = 0
                    summary["total_frames_estimate"] = None
                continue

            completed_filenames.add(res["filename"])
            if res["success"]:
                success_count += 1
            else:
                failure_count += 1
            results.append(res)

            summary["processed_files"] = len(results)
            summary["success_count"] = success_count
            summary["failure_count"] = failure_count
            summary["updated_at"] = time.time()
            summary["duration_seconds"] = time.time() - t_start
            summary["results"] = results
            if summary["current_filename"] == res["filename"]:
                summary["current_filename"] = None
                summary["current_frame"] = 0
                summary["total_frames_estimate"] = None
            await persist_summary()
    finally:
        await progress_queue.put(None)
        if not progress_task.done():
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await progress_task

    final_status = "cancelled" if cancelled_count > 0 else "completed" if success_count > 0 else "failed"
    summary["status"] = final_status
    summary["current_filename"] = None
    summary["current_frame"] = 0
    summary["total_frames_estimate"] = None
    summary["updated_at"] = time.time()
    summary["duration_seconds"] = time.time() - t_start

    if final_status == "cancelled":
        await persist_summary()
        return

    def write_errors():
        errors_path = os.path.join(JOBS_DIR, job_id, "errors.csv")
        with open(errors_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["filename", "error"])
            for r in results:
                if not r["success"]:
                    writer.writerow([r["filename"], r["error"]])

    def create_zip_file():
        job_dir = os.path.join(JOBS_DIR, job_id)
        zip_path = os.path.join(job_dir, "batch.zip")
        temp_path = os.path.join(job_dir, "batch.zip.tmp")
        with zipfile.ZipFile(temp_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            zipf.writestr("summary.json", json.dumps(summary, indent=2))
            errors_path = os.path.join(job_dir, "errors.csv")
            if os.path.exists(errors_path):
                zipf.write(errors_path, "errors.csv")
            outputs_dir = os.path.join(job_dir, "outputs")
            if os.path.exists(outputs_dir):
                for root, _, files in os.walk(outputs_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.join("outputs", file)
                        zipf.write(file_path, arcname)
        os.replace(temp_path, zip_path)

    # The download route serves batch.zip as soon as the status is final, so
    # publish that status only after the archive is complete.
    try:
        if failure_count > 0:
            await asyncio.to_thread(write_errors)
        await asyncio.to_thread(create_zip_file)
    finally:
        await persist_summary()
