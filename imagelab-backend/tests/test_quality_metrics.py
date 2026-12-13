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
