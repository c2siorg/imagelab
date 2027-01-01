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


def _write_test_image(path) -> None:
    ok, encoded = cv2.imencode(".png", np.zeros((8, 8, 3), dtype=np.uint8))
    assert ok
    path.write_bytes(encoded.tobytes())


@pytest.mark.anyio
async def test_queued_image_notices_cancellation_while_slots_are_busy(temp_jobs_dir, monkeypatch):
    job_id = "job-queued-cancel"
    job_dir = temp_jobs_dir / job_id
    job_dir.mkdir()
    _write_summary(job_dir, job_id)

    slot = asyncio.Semaphore(1)
    await slot.acquire()
    monkeypatch.setattr(batch_executor, "semaphore", slot)
    try:
        task = asyncio.create_task(
            batch_executor.process_single_image(job_id, "queued.png", PipelineGraph(nodes=[], edges=[]), "png")
        )
        await asyncio.sleep(0.05)
        batch_executor.request_batch_cancellation(job_id)
        result = await asyncio.wait_for(task, timeout=1.0)
    finally:
        slot.release()

    assert result["cancelled"] is True


@pytest.mark.anyio
async def test_run_batch_job_skips_queued_files_after_real_cancellation(temp_jobs_dir, monkeypatch):
    job_id = "job-real-mid-cancel"
    job_dir = temp_jobs_dir / job_id
    inputs_dir = job_dir / "inputs"
    inputs_dir.mkdir(parents=True)
    for filename in ("first.png", "second.png", "third.png"):
        _write_test_image(inputs_dir / filename)

    monkeypatch.setattr(batch_executor, "semaphore", asyncio.Semaphore(1))
    real_execute = batch_executor.execute_pipeline

    def cancel_and_execute(request):
        batch_executor.request_batch_cancellation(job_id)
        return real_execute(request)

    monkeypatch.setattr(batch_executor, "execute_pipeline", cancel_and_execute)

    await asyncio.wait_for(
        batch_executor.run_batch_job(
            job_id,
            ["first.png", "second.png", "third.png"],
            PipelineGraph(nodes=[], edges=[]),
            "png",
        ),
        timeout=5.0,
    )

    with open(job_dir / "summary.json", encoding="utf-8") as f:
        summary = json.load(f)
    assert summary["status"] == "cancelled"
    assert summary["processed_files"] == 1
    assert len(summary["results"]) == 1
    assert not (job_dir / "batch.zip").exists()
    assert len(list((job_dir / "outputs").iterdir())) == 1


def _write_test_video(path: str, frame_count: int = 4, fps: float = 8.0) -> bool:
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (32, 24))
    if not writer.isOpened():
        writer.release()
        return False
    for index in range(frame_count):
        writer.write(np.full((24, 32, 3), index * 40, dtype=np.uint8))
    writer.release()
    return True


def test_video_cancellation_stops_mid_video_and_cleans_temp_output(temp_jobs_dir):
    job_id = "job-video-cancel"
    job_dir = temp_jobs_dir / job_id
    inputs_dir = job_dir / "inputs"
    inputs_dir.mkdir(parents=True)
    if not _write_test_video(str(inputs_dir / "clip.mp4")):
        pytest.skip("Installed OpenCV build cannot create mp4v test videos")
    _write_summary(job_dir, job_id)

    cancel_calls = 0
    progress_frames = []

    def cancel_after_two_checks():
        nonlocal cancel_calls
        cancel_calls += 1
        return cancel_calls > 2

    with pytest.raises(batch_executor.BatchJobCancelled):
        batch_executor._process_video_file(
            job_id,
            "clip.mp4",
            PipelineGraph(nodes=[], edges=[]),
            lambda frame, _estimate: progress_frames.append(frame),
            cancel_after_two_checks,
        )

    assert cancel_calls >= 3
    assert any(frame > 0 for frame in progress_frames)
    assert not (job_dir / "outputs" / "clip_processed.mp4").exists()
    assert not (job_dir / "outputs" / ".clip_processed.tmp.mp4").exists()


def test_list_batch_jobs_orders_newest_first_and_paginates(client, temp_jobs_dir):
    _write_summary(temp_jobs_dir / "older", "older", status="completed", created_at=100.0)
    _write_summary(temp_jobs_dir / "newest", "newest", status="failed", created_at=300.0)
    _write_summary(temp_jobs_dir / "middle", "middle", status="processing", created_at=200.0)

    response = client.get("/api/v1/batch-jobs?limit=2&offset=0")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert data["limit"] == 2
    assert data["offset"] == 0
    assert [item["job_id"] for item in data["items"]] == ["newest", "middle"]

    second_page = client.get("/api/v1/batch-jobs?limit=2&offset=2").json()
    assert [item["job_id"] for item in second_page["items"]] == ["older"]


def test_list_batch_jobs_filters_by_status(client, temp_jobs_dir):
    _write_summary(temp_jobs_dir / "done", "done", status="completed")
    _write_summary(temp_jobs_dir / "failed", "failed", status="failed")
    _write_summary(temp_jobs_dir / "active", "active", status="processing")

    response = client.get("/api/v1/batch-jobs?status=failed")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert [item["job_id"] for item in data["items"]] == ["failed"]


def test_list_batch_jobs_skips_incomplete_job_directories(client, temp_jobs_dir):
    _write_summary(temp_jobs_dir / "valid", "valid", status="completed")
    (temp_jobs_dir / "not-a-job").mkdir()
    (temp_jobs_dir / "bad-json").mkdir()
    (temp_jobs_dir / "bad-json" / "summary.json").write_text("not json", encoding="utf-8")

    response = client.get("/api/v1/batch-jobs")

    assert response.status_code == 200
    assert [item["job_id"] for item in response.json()["items"]] == ["valid"]
