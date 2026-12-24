import asyncio
import json
from contextlib import asynccontextmanager
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.exceptions import register_exception_handlers
from app.models.graph import PipelineGraph
from app.routers import batch as batch_router
from app.services import batch_executor


@asynccontextmanager
async def _no_db_lifespan(a: FastAPI):
    yield


app_for_testing = FastAPI(lifespan=_no_db_lifespan)
app_for_testing.include_router(batch_router.router, prefix="/api")
register_exception_handlers(app_for_testing)


@pytest.fixture
def client():
    with TestClient(app_for_testing) as c:
        yield c


@pytest.fixture(autouse=True)
def temp_jobs_dir(tmp_path):
    temp_jobs = tmp_path / "jobs"
    temp_jobs.mkdir()
    with (
        patch("app.services.batch_executor.JOBS_DIR", str(temp_jobs)),
        patch("app.routers.batch.JOBS_DIR", str(temp_jobs)),
    ):
        yield temp_jobs


def _write_summary(job_dir, job_id: str, status: str = "processing", **extra):
    job_dir.mkdir(parents=True, exist_ok=True)
    data = {
        "job_id": job_id,
        "status": status,
        "total_files": 2,
        "processed_files": 0,
        "success_count": 0,
        "failure_count": 0,
        "created_at": 1000.0,
        "updated_at": 1000.0,
        "duration_seconds": 0.0,
        "results": [],
    }
    data.update(extra)
    with open(job_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(data, f)
    return data


def test_cancel_processing_job_creates_marker(client, temp_jobs_dir):
    job_id = "job-to-cancel"
    _write_summary(temp_jobs_dir / job_id, job_id)

    response = client.post(f"/api/v1/batch-jobs/{job_id}/cancel")

    assert response.status_code == 202
    assert response.json() == {"job_id": job_id, "cancellation_requested": True}
    assert (temp_jobs_dir / job_id / batch_executor.CANCEL_MARKER_NAME).exists()
    assert client.get(f"/api/v1/batch-jobs/{job_id}").json()["status"] == "processing"


@pytest.mark.parametrize("status", ["completed", "failed", "cancelled"])
def test_cancel_finished_job_returns_409(client, temp_jobs_dir, status):
    job_id = f"job-{status}"
    _write_summary(temp_jobs_dir / job_id, job_id, status=status)

    response = client.post(f"/api/v1/batch-jobs/{job_id}/cancel")

    assert response.status_code == 409
    assert response.json()["detail"] == f"Batch job is already {status}"
    assert not (temp_jobs_dir / job_id / batch_executor.CANCEL_MARKER_NAME).exists()


def test_cancel_missing_job_returns_404(client, temp_jobs_dir):
    response = client.post("/api/v1/batch-jobs/no-such-job/cancel")

    assert response.status_code == 404
    assert response.json()["detail"] == "Batch job not found"


def test_download_cancelled_job_returns_400(client, temp_jobs_dir):
    job_id = "job-cancelled-zip"
    _write_summary(temp_jobs_dir / job_id, job_id, status="cancelled")

    response = client.get(f"/api/v1/batch-jobs/{job_id}/download")

    assert response.status_code == 400
    assert response.json()["detail"] == "Batch job was cancelled; no ZIP bundle is available"


@pytest.mark.anyio
async def test_run_batch_job_cancels_when_marker_already_exists(temp_jobs_dir):
    job_id = "job-cancelled-before-start"
    job_dir = temp_jobs_dir / job_id
    job_dir.mkdir()
    (job_dir / batch_executor.CANCEL_MARKER_NAME).write_text("cancelled\n", encoding="utf-8")

    await batch_executor.run_batch_job(
        job_id,
        ["first.png", "second.png"],
        PipelineGraph(nodes=[], edges=[]),
        "png",
    )

    with open(job_dir / "summary.json", encoding="utf-8") as f:
        summary = json.load(f)
    assert summary["status"] == "cancelled"
    assert summary["processed_files"] == 0
    assert summary["results"] == []
    assert not (job_dir / "batch.zip").exists()


@pytest.mark.anyio
async def test_cancellation_stops_files_that_have_not_started(temp_jobs_dir, monkeypatch):
    job_id = "job-cancel-mid"
    job_dir = temp_jobs_dir / job_id
    _write_summary(job_dir, job_id)

    started = []
    monkeypatch.setattr(batch_executor, "semaphore", asyncio.Semaphore(1))

    async def fake_process(job_id, filename, graph, image_format):
        async with batch_executor.semaphore:
            if batch_executor.is_cancel_requested(job_id):
                return {
                    "filename": filename,
                    "success": False,
                    "output_filename": None,
                    "error": "Cancelled",
                    "cancelled": True,
                }
            started.append(filename)
            batch_executor.request_batch_cancellation(job_id)
            return {
                "filename": filename,
                "success": True,
                "output_filename": f"{filename}.out",
                "error": None,
            }

    monkeypatch.setattr(batch_executor, "process_single_image", fake_process)

    await batch_executor.run_batch_job(
        job_id,
        ["first.png", "second.png", "third.png"],
        PipelineGraph(nodes=[], edges=[]),
        "png",
    )

    with open(job_dir / "summary.json", encoding="utf-8") as f:
        summary = json.load(f)
    assert summary["status"] == "cancelled"
    assert len(started) == 1
    assert summary["processed_files"] == 1
    assert len(summary["results"]) == 1
    assert not (job_dir / "batch.zip").exists()


def _write_test_video(path: str, frame_count: int = 4, fps: float = 8.0) -> bool:
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (32, 24))
    if not writer.isOpened():
        writer.release()
        return False
    for index in range(frame_count):
        writer.write(np.full((24, 32, 3), index * 40, dtype=np.uint8))
    writer.release()
    return True


def test_video_cancellation_stops_before_writing_output(temp_jobs_dir):
    job_id = "job-video-cancel"
    job_dir = temp_jobs_dir / job_id
    inputs_dir = job_dir / "inputs"
    inputs_dir.mkdir(parents=True)
    if not _write_test_video(str(inputs_dir / "clip.mp4")):
        pytest.skip("Installed OpenCV build cannot create mp4v test videos")
    _write_summary(job_dir, job_id)

    with pytest.raises(batch_executor.BatchJobCancelled):
        batch_executor._process_video_file(
            job_id,
            "clip.mp4",
            PipelineGraph(nodes=[], edges=[]),
            lambda *_args: None,
            lambda: True,
        )

    assert not (job_dir / "outputs" / "clip_processed.mp4").exists()
    assert not (job_dir / "outputs" / ".clip_processed.tmp.mp4").exists()
