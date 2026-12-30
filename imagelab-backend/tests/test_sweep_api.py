from unittest.mock import patch

import numpy as np

from app.services import sweep_executor
from app.utils.image import decode_base64_image, encode_image_base64

SWEEP_URL = "/api/v1/pipeline/sweep"

GRAY_STEP = {"type": "imageconversions_grayimage", "block_id": "gray-1", "params": {}}
BINARY_STEP = {
    "type": "imageconversions_graytobinary",
    "block_id": "bin-1",
    "params": {"thresholdValue": 127, "maxValue": 255},
}


def test_sweep_prefix_executes_once(client, sample_image_b64):
    """Prefix steps before target_block_id must execute only once across all variants."""
    executed_ids: list[str | None] = []
    real_execute_step = sweep_executor._execute_step

    def spy_execute_step(step, image):
        executed_ids.append(step.block_id)
        return real_execute_step(step, image)

    with patch("app.services.sweep_executor._execute_step", side_effect=spy_execute_step):
        response = client.post(
            SWEEP_URL,
            json={
                "image": sample_image_b64,
                "image_format": "png",
                "pipeline": [GRAY_STEP, BINARY_STEP],
                "target_block_id": "bin-1",
                "axes": [{"param": "thresholdValue", "values": [50, 100, 150, 200]}],
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["prefix_cached"] is True
    assert len(data["variants"]) == 4
    assert executed_ids.count("gray-1") == 1
    assert executed_ids.count("bin-1") == 4
    for variant, expected_thresh in zip(data["variants"], [50, 100, 150, 200], strict=True):
        assert variant["params"] == {"thresholdValue": expected_thresh}
        assert variant["error"] is None
        assert variant["image"] is not None


def test_sweep_2d_grid_in_graph_mode(client, sample_image_b64):
    """2D parameter sweep works with a compiled PipelineGraph."""
    graph = {
        "nodes": [
            {"id": "n-gray", "type": "imageconversions_grayimage", "params": {}},
            {
                "id": "n-bin",
                "type": "imageconversions_graytobinary",
                "params": {"thresholdValue": 127, "maxValue": 255},
            },
        ],
        "edges": [{"from": "n-gray", "to": "n-bin"}],
    }
    response = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "graph": graph,
            "target_block_id": "n-bin",
            "axes": [
                {"param": "thresholdValue", "values": [64, 128]},
                {"param": "maxValue", "values": [200, 255]},
            ],
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["variants"]) == 4
    combos = [v["params"] for v in data["variants"]]
    assert combos == [
        {"thresholdValue": 64, "maxValue": 200},
        {"thresholdValue": 64, "maxValue": 255},
        {"thresholdValue": 128, "maxValue": 200},
        {"thresholdValue": 128, "maxValue": 255},
    ]
    assert all(v["error"] is None and v["image"] is not None for v in data["variants"])


def test_sweep_per_variant_error_isolation(client, sample_image_b64):
    """An invalid parameter value on one variant must not fail the rest of the sweep."""
    response = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [GRAY_STEP, BINARY_STEP],
            "target_block_id": "bin-1",
            "axes": [{"param": "thresholdValue", "values": [80, "not-a-number", 180]}],
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["variants"]) == 3
    assert data["variants"][0]["error"] is None
    assert data["variants"][0]["image"] is not None
    assert data["variants"][1]["error"] is not None
    assert data["variants"][1]["image"] is None
    assert data["variants"][2]["error"] is None
    assert data["variants"][2]["image"] is not None


def test_sweep_missing_target_block_returns_400(client, sample_image_b64):
    """Missing target_block_id returns HTTP 400."""
    response = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [GRAY_STEP, BINARY_STEP],
            "target_block_id": "does-not-exist",
            "axes": [{"param": "thresholdValue", "values": [100, 150]}],
        },
    )

    assert response.status_code == 400
    assert "does-not-exist" in response.json()["detail"]


def test_sweep_exceeding_max_variants_returns_422(client, sample_image_b64):
    """Sweeps exceeding 16 Cartesian variants are rejected with HTTP 422."""
    response = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [GRAY_STEP, BINARY_STEP],
            "target_block_id": "bin-1",
            "axes": [
                {"param": "thresholdValue", "values": [10, 20, 30, 40, 50]},
                {"param": "maxValue", "values": [200, 210, 220, 230]},
            ],
        },
    )

    assert response.status_code == 422


def test_sweep_thumbnail_max_size_clamping(client):
    """thumbnail_max_size resizes outputs proportionally and clamps to [64, 512]."""
    large_img = np.full((600, 800, 3), 128, dtype=np.uint8)
    large_b64 = encode_image_base64(large_img, "png")

    for requested_size, expected_max_dim in [(128, 128), (10, 64), (1024, 512)]:
        response = client.post(
            SWEEP_URL,
            json={
                "image": large_b64,
                "image_format": "png",
                "pipeline": [GRAY_STEP, BINARY_STEP],
                "target_block_id": "bin-1",
                "axes": [{"param": "thresholdValue", "values": [127]}],
                "thumbnail_max_size": requested_size,
            },
        )
        assert response.status_code == 200
        variant_b64 = response.json()["variants"][0]["image"]
        decoded = decode_base64_image(variant_b64)
        assert max(decoded.shape[:2]) == expected_max_dim


def test_sweep_isolates_typeerror_and_cv2_error(client, sample_image_b64):
    """TypeError and cv2.error on individual variants are isolated instead of returning 500."""
    blur_resp = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [
                {"type": "blurring_applyblur", "block_id": "blur-1", "params": {"widthSize": 3, "heightSize": 3}}
            ],
            "target_block_id": "blur-1",
            "axes": [{"param": "widthSize", "values": [3, {}]}],
        },
    )
    assert blur_resp.status_code == 200
    blur_variants = blur_resp.json()["variants"]
    assert blur_variants[0]["error"] is None
    assert blur_variants[0]["image"] is not None
    assert blur_variants[1]["error"] is not None
    assert blur_variants[1]["image"] is None

    dilate_resp = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [{"type": "filtering_dilation", "block_id": "dilate-1", "params": {"iteration": 1}}],
            "target_block_id": "dilate-1",
            "axes": [{"param": "iteration", "values": [1, 10**12]}],
        },
    )
    assert dilate_resp.status_code == 200
    dilate_variants = dilate_resp.json()["variants"]
    assert dilate_variants[0]["error"] is None
    assert dilate_variants[0]["image"] is not None
    assert dilate_variants[1]["error"] is not None
    assert dilate_variants[1]["image"] is None


def test_sweep_with_suffix_steps(client, sample_image_b64):
    """Steps after target_block_id execute for every variant while prefix runs once."""
    executed_ids: list[str | None] = []
    real_execute_step = sweep_executor._execute_step

    def spy_execute_step(step, image):
        executed_ids.append(step.block_id)
        return real_execute_step(step, image)

    blur_step = {"type": "blurring_applyblur", "block_id": "blur-1", "params": {"widthSize": 1, "heightSize": 1}}
    with patch("app.services.sweep_executor._execute_step", side_effect=spy_execute_step):
        response = client.post(
            SWEEP_URL,
            json={
                "image": sample_image_b64,
                "image_format": "png",
                "pipeline": [GRAY_STEP, blur_step, BINARY_STEP],
                "target_block_id": "blur-1",
                "axes": [{"param": "widthSize", "values": [1, 5]}],
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert len(data["variants"]) == 2
    assert all(v["error"] is None and v["image"] is not None for v in data["variants"])
    assert executed_ids.count("gray-1") == 1
    assert executed_ids.count("blur-1") == 2
    assert executed_ids.count("bin-1") == 2


def test_sweep_rejects_noop_target_block_with_400(client, sample_image_b64):
    """Targeting a NOOP block returns HTTP 400."""
    response = client.post(
        SWEEP_URL,
        json={
            "image": sample_image_b64,
            "image_format": "png",
            "pipeline": [{"type": "basic_writeimage", "block_id": "write-1", "params": {}}],
            "target_block_id": "write-1",
            "axes": [{"param": "quality", "values": [80, 90]}],
        },
    )
    assert response.status_code == 400
