import base64

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _encode_png(img: np.ndarray) -> str:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return base64.b64encode(buf.tobytes()).decode("ascii")


def test_quality_metrics_identical_images():
    img = np.full((32, 32, 3), 128, dtype=np.uint8)
    b64 = _encode_png(img)
    resp = client.post("/api/v1/pipeline/metrics", json={"original_image": b64, "processed_image": b64})
    assert resp.status_code == 200
    data = resp.json()
    assert data["mse"] == 0.0
    assert data["mae"] == 0.0
    assert data["psnr"] is None
    assert data["ssim"] == 1.0


def test_quality_metrics_blurred_image():
    rng = np.random.default_rng(42)
    img = rng.integers(0, 256, size=(32, 32, 3), dtype=np.uint8)
    blurred = cv2.GaussianBlur(img, (5, 5), 1.5)
    resp = client.post(
        "/api/v1/pipeline/metrics",
        json={"original_image": _encode_png(img), "processed_image": _encode_png(blurred)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mse"] > 0.0
    assert data["psnr"] is not None and data["psnr"] > 0.0
    assert 0.0 <= data["ssim"] < 1.0


def test_quality_metrics_dimension_mismatch_returns_400():
    img_a = np.zeros((16, 16, 3), dtype=np.uint8)
    img_b = np.zeros((24, 24, 3), dtype=np.uint8)
    resp = client.post(
        "/api/v1/pipeline/metrics",
        json={"original_image": _encode_png(img_a), "processed_image": _encode_png(img_b)},
    )
    assert resp.status_code == 400


def test_quality_metrics_constant_offset_and_grayscale():
    ref = np.full((32, 32), 100, dtype=np.uint8)
    tgt = np.full((32, 32), 110, dtype=np.uint8)
    resp = client.post(
        "/api/v1/pipeline/metrics",
        json={"original_image": _encode_png(ref), "processed_image": _encode_png(tgt)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mse"] == 100.0
    assert data["mae"] == 10.0
    assert abs(data["psnr"] - round(float(10.0 * np.log10((255.0**2) / 100.0)), 4)) < 1e-4
    assert 0.0 < data["ssim"] < 1.0


def test_quality_metrics_detects_bgra_alpha_change():
    bgr = np.full((24, 24, 3), 120, dtype=np.uint8)
    bgra_a = np.dstack([bgr, np.full((24, 24), 255, dtype=np.uint8)])
    bgra_b = np.dstack([bgr, np.full((24, 24), 100, dtype=np.uint8)])
    resp = client.post(
        "/api/v1/pipeline/metrics",
        json={"original_image": _encode_png(bgra_a), "processed_image": _encode_png(bgra_b)},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mse"] > 0.0
    assert data["psnr"] is not None
    assert data["ssim"] < 1.0


def test_quality_metrics_empty_input_returns_400():
    b64 = _encode_png(np.zeros((16, 16, 3), dtype=np.uint8))
    empty_first = {"original_image": "", "processed_image": b64}
    empty_second = {"original_image": b64, "processed_image": ""}
    assert client.post("/api/v1/pipeline/metrics", json=empty_first).status_code == 400
    assert client.post("/api/v1/pipeline/metrics", json=empty_second).status_code == 400
