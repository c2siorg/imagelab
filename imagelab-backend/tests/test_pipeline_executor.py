import base64

import cv2
import numpy as np
import pytest

from app.exceptions import PipelineExecutionError
from app.models.pipeline import PipelineRequest, PipelineStep
from app.operators.conversions.invert_image import InvertImage
from app.services import pipeline_executor
from app.services.pipeline_executor import encode_image_bytes, execute_pipeline, execute_pipeline_array
from app.services.python_exporter import export_pipeline_to_python
from app.utils.image import decode_base64_image


def cached_step(block_id="block"):
    return {
        "index": 1,
        "block_id": block_id,
        "type": "imageconversions_grayimage",
        "image_bytes": encode_image_bytes(np.zeros((2, 2, 3), dtype=np.uint8), "png"),
        "image_format": "png",
        "timing_ms": 1.0,
    }


def test_empty_pipeline(make_request):
    res = execute_pipeline(make_request([]))
    assert res.success is True
    assert res.image is not None


def test_noop_steps_are_skipped(make_request, sample_image_b64):
    steps = [
        PipelineStep(type="basic_readimage"),
        PipelineStep(type="basic_writeimage"),
    ]
    res = execute_pipeline(make_request(steps))
    assert res.success is True
    # NOOP steps should leave the image bytes unchanged
    assert res.image == sample_image_b64


def test_single_operator(make_request):
    pipeline_executor._EXECUTION_CACHE.clear()
    steps = [PipelineStep(type="imageconversions_grayimage", block_id="gray-block")]
    res = execute_pipeline(make_request(steps))
    assert res.success is True
    assert res.execution_id is not None
    assert len(res.step_results) == 1
    assert res.step_results[0].block_id == "gray-block"
    assert res.step_results[0].thumbnail is not None
    assert res.step_results[0].has_full_image is True
    # grayscale output should be 2-D or single-channel 3-D
    output = decode_base64_image(res.image)
    assert output.ndim == 2 or (output.ndim == 3 and output.shape[2] == 1), "expected grayscale output"
    cached = pipeline_executor._EXECUTION_CACHE[res.execution_id]["steps"]["gray-block"]
    assert isinstance(cached["image_bytes"], bytes)
    assert "image" not in cached


def test_multi_step_pipeline(make_request, sample_image_b64):
    steps = [
        PipelineStep(type="imageconversions_grayimage", block_id="gray-block"),
        PipelineStep(
            type="blurring_applygaussianblur",
            block_id="blur-block",
            params={"widthSize": 3, "heightSize": 3},
        ),
    ]
    res = execute_pipeline(make_request(steps))
    assert res.success is True
    assert res.image is not None
    assert [step.block_id for step in res.step_results] == ["gray-block", "blur-block"]
    assert res.image != sample_image_b64  # blurred grayscale must differ from original


def test_unknown_operator_gives_clear_error(make_request):
    res = execute_pipeline(make_request([PipelineStep(type="not_a_real_op", block_id="bad-block")]))
    assert res.success is False
    assert res.step == 1
    assert res.error_block_id == "bad-block"
    assert len(res.step_results) == 1
    assert res.step_results[0].success is False
    assert "at step 1" in res.error
    assert "not_a_real_op" in res.error
    assert "Unknown operator" in res.error


def test_empty_crop_rectangle_surfaces_as_pipeline_error(make_request):
    steps = [
        PipelineStep(type="geometric_cropimage", block_id="crop-block", params={"x1": 0, "y1": 0, "x2": 0, "y2": 0})
    ]
    with pytest.raises(PipelineExecutionError) as exc_info:
        execute_pipeline(make_request(steps))
    assert exc_info.value.step_id == "crop-block"
    assert exc_info.value.step_type == "geometric_cropimage"
    assert "crop rectangle" in exc_info.value.user_friendly_message


def test_error_includes_correct_step_index(make_request):
    steps = [
        PipelineStep(type="imageconversions_grayimage", block_id="gray-block"),
        PipelineStep(type="bad_operator_step_one", block_id="bad-block"),
    ]
    res = execute_pipeline(make_request(steps))
    assert res.success is False
    assert res.step == 2  # first step succeeds, second (1-indexed: 2) should fail
    assert res.error_block_id == "bad-block"
    assert len(res.step_results) == 2
    assert res.step_results[1].success is False
    assert "at step 2" in res.error
    assert "bad_operator_step_one" in res.error


def test_bad_image_data_fails_at_decode():
    req = PipelineRequest(image="!!!invalid_base64!!!", pipeline=[])
    res = execute_pipeline(req)
    assert res.success is False
    assert res.step == 0  # 0 = decode phase, before any pipeline step runs
    assert "decode" in res.error.lower() or "base64" in res.error.lower()


def test_valid_base64_but_invalid_image_fails():
    garbage = base64.b64encode(b"this is not image data").decode()
    req = PipelineRequest(image=garbage, pipeline=[])
    res = execute_pipeline(req)
    assert res.success is False
    assert res.step == 0


def test_pipeline_is_deterministic(make_request):
    steps = [PipelineStep(type="imageconversions_grayimage")]
    r1 = execute_pipeline(make_request(steps))
    r2 = execute_pipeline(make_request(steps))
    assert r1.success is True
    assert r2.success is True
    assert r1.image == r2.image


def test_execution_cache_evicts_expired_entries(monkeypatch):
    pipeline_executor._EXECUTION_CACHE.clear()
    current_time = 1000.0

    monkeypatch.setattr(pipeline_executor, "EXECUTION_CACHE_TTL_SECONDS", 10)
    monkeypatch.setattr(pipeline_executor.time, "time", lambda: current_time)
    pipeline_executor._store_execution("old-execution", {"block": cached_step()})

    current_time = 1011.0

    assert pipeline_executor.inspect_step("old-execution", "block") is None
    assert "old-execution" not in pipeline_executor._EXECUTION_CACHE


def test_execution_cache_updates_last_accessed_on_inspect(monkeypatch):
    pipeline_executor._EXECUTION_CACHE.clear()
    current_time = 1000.0

    monkeypatch.setattr(pipeline_executor.time, "time", lambda: current_time)
    pipeline_executor._store_execution("execution", {"block": cached_step()})

    current_time = 1005.0

    assert pipeline_executor.inspect_step("execution", "block") is not None
    assert pipeline_executor._EXECUTION_CACHE["execution"]["last_accessed_at"] == 1005.0


def test_execution_cache_evicts_least_recently_used_entry_when_max_exceeded(monkeypatch):
    pipeline_executor._EXECUTION_CACHE.clear()
    current_time = 1000.0

    monkeypatch.setattr(pipeline_executor, "MAX_EXECUTION_CACHE_ENTRIES", 2)
    monkeypatch.setattr(pipeline_executor.time, "time", lambda: current_time)

    pipeline_executor._store_execution("execution-1", {"block-1": cached_step("block-1")})
    current_time = 1001.0
    pipeline_executor._store_execution("execution-2", {"block-2": cached_step("block-2")})
    current_time = 1002.0
    assert pipeline_executor.inspect_step("execution-1", "block-1") is not None
    current_time = 1003.0
    pipeline_executor._store_execution("execution-3", {"block-3": cached_step("block-3")})

    assert "execution-2" not in pipeline_executor._EXECUTION_CACHE
    assert set(pipeline_executor._EXECUTION_CACHE) == {"execution-1", "execution-3"}


def test_calculate_histogram_large_image_fallback():
    # Create a dummy large image (e.g. 3000 x 1000 x 3)
    large_image = np.zeros((3000, 1000, 3), dtype=np.uint8)
    large_image[0, 0] = [10, 20, 30]

    # Calculate histogram
    hist = pipeline_executor.calculate_histogram(large_image)

    # The original image shape should NOT be mutated/modified
    assert large_image.shape == (3000, 1000, 3)

    # Check that bins are calculated correctly
    assert hist.bins == list(range(256))
    assert len(hist.luminance) == 256
    assert len(hist.red) == 256
    assert len(hist.green) == 256
    assert len(hist.blue) == 256


def test_calculate_histogram_normal_image_no_downsample():
    # Create a dummy image within the threshold (e.g. 100 x 100 x 3)
    normal_image = np.zeros((100, 100, 3), dtype=np.uint8)
    hist = pipeline_executor.calculate_histogram(normal_image)

    # For a completely black 100x100 BGR image, the pixel sum should be 100 * 100 = 10000
    assert sum(hist.luminance) == 10000
    assert sum(hist.red) == 10000


def test_macro_blend_execution_and_unrolling(make_request):
    steps = [
        PipelineStep(
            type="macro_blend",
            block_id="blend_1",
            params={
                "alpha": 0.5,
                "op1_branch": [{"type": "imageconversions_grayimage"}],
                "op2_branch": [{"type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}}],
            },
        )
    ]

    res = execute_pipeline(make_request(steps))
    assert res.success is True
    assert res.image is not None
    assert len(res.step_results) == 1


def test_macro_if_else_execution_branch_routing(make_request):
    black_img = base64.b64encode(pipeline_executor.encode_image_bytes(np.zeros((50, 50, 3), dtype=np.uint8))).decode()
    white_img = base64.b64encode(
        pipeline_executor.encode_image_bytes(np.full((50, 50, 3), 255, dtype=np.uint8))
    ).decode()

    steps = [
        PipelineStep(
            type="macro_if_else",
            block_id="if_else_1",
            params={
                "metric": "mean_brightness",
                "comparator": ">",
                "threshold": 100.0,
                "if_branch": [{"type": "imageconversions_grayimage"}],
                "else_branch": [{"type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}}],
            },
        )
    ]

    # White image -> mean > 100 is True -> executes if_branch (grayimage)
    req_white = PipelineRequest(image=white_img, pipeline=steps)
    res_white = execute_pipeline(req_white)
    assert res_white.success is True
    out_white = decode_base64_image(res_white.image)
    assert out_white.ndim == 2 or (out_white.ndim == 3 and out_white.shape[2] == 1)

    # Black image -> mean > 100 is False -> executes else_branch (applyblur)
    req_black = PipelineRequest(image=black_img, pipeline=steps)
    res_black = execute_pipeline(req_black)
    assert res_black.success is True
    out_black = decode_base64_image(res_black.image)
    assert out_black.ndim == 3 and out_black.shape[2] == 3


@pytest.mark.parametrize("channels", [3, 4])
@pytest.mark.parametrize(
    ("bgr", "is_bright"),
    [
        ((0, 255, 255), True),  # yellow: gray 226, blue 0
        ((0, 255, 0), True),  # green: gray 150, blue 0
        ((255, 0, 0), False),  # blue: gray 29, blue 255
        ((0, 0, 255), False),  # red: gray 76, blue 0
    ],
)
def test_mean_brightness_uses_all_color_channels(bgr, is_bright, channels):
    """The If block measures gray level, not just the blue channel, in the app and in exported scripts."""
    image = np.full((8, 8, channels), (*bgr, 255)[:channels], dtype=np.uint8)
    step = PipelineStep(
        type="macro_if_else",
        params={"metric": "mean_brightness", "comparator": ">", "threshold": 128},
        branches={
            "then": [PipelineStep(type="imageconversions_invertimage")],
            "else": [],
        },
    )
    expected = InvertImage({}).compute(image) if is_bright else image

    np.testing.assert_array_equal(execute_pipeline_array(image, [step]), expected)

    code, _ = export_pipeline_to_python([step])
    script: dict = {}
    exec(code, script)
    np.testing.assert_array_equal(script["run_pipeline"](image.copy()), expected)


@pytest.mark.parametrize("shape", [(8, 8), (8, 8, 1)])
def test_mean_brightness_on_grayscale(shape):
    params = {"metric": "mean_brightness", "comparator": ">", "threshold": 128}
    assert pipeline_executor._evaluate_condition(np.full(shape, 200, dtype=np.uint8), params)
    assert not pipeline_executor._evaluate_condition(np.full(shape, 50, dtype=np.uint8), params)


@pytest.mark.parametrize(
    ("img1_shape", "img2_shape"),
    [
        ((50, 50, 4), (50, 50, 3)),  # BGRA + BGR
        ((50, 50, 3), (50, 50, 4)),  # BGR + BGRA
        ((50, 50), (50, 50, 4)),  # Grayscale + BGRA
        ((50, 50, 4), (50, 50)),  # BGRA + Grayscale
        ((50, 50), (50, 50, 3)),  # Grayscale + BGR
        ((50, 50, 3), (50, 50)),  # BGR + Grayscale
    ],
)
def test_macro_blend_channel_depth_combinations(img1_shape, img2_shape):
    """macro_blend promotes both branches to the larger channel count, whichever branch has it."""
    img1 = np.full(img1_shape, 128, dtype=np.uint8)
    img2 = np.full(img2_shape, 200, dtype=np.uint8)

    step = PipelineStep(
        type="macro_blend",
        params={"alpha": 0.5, "beta": 0.5},
        branches={"left": [], "right": []},
    )

    # Mock _run_sub_pipeline to return our respective channel images
    call_count = 0

    def fake_sub_pipeline(branch, _image):
        nonlocal call_count
        call_count += 1
        return img1 if call_count == 1 else img2

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(pipeline_executor, "_run_sub_pipeline", fake_sub_pipeline)
        res = pipeline_executor._execute_macro_blend(step, img1)
        assert isinstance(res, np.ndarray)
        expected_channels = max(1 if img.ndim == 2 else img.shape[2] for img in (img1, img2))
        actual_channels = 1 if res.ndim == 2 else res.shape[2]
        assert actual_channels == expected_channels


def test_arithmetic_add_weighted_operator():
    """ArithmeticAddWeighted executes cleanly with dtype=-1 across diverse channel formats."""
    from app.operators.arithmetic.add_weighted import ArithmeticAddWeighted

    op = ArithmeticAddWeighted({"alpha": 0.6, "beta": 0.4, "gamma": 10.0})

    # 1. Default (src2 defaults to copy of image)
    bgr = np.full((40, 40, 3), 100, dtype=np.uint8)
    res_bgr = op.compute(bgr)
    assert isinstance(res_bgr, np.ndarray)
    assert res_bgr.shape == (40, 40, 3)

    # 2. BGR image + BGRA image2
    bgra = np.full((40, 40, 4), 150, dtype=np.uint8)
    op_mixed = ArithmeticAddWeighted({"image2": bgra})
    res_mixed = op_mixed.compute(bgr)
    assert isinstance(res_mixed, np.ndarray)
    assert res_mixed.shape == (40, 40, 4)

    # 3. BGRA image + BGR image2
    op_bgra = ArithmeticAddWeighted({"image2": bgr})
    res_bgra = op_bgra.compute(bgra)
    assert isinstance(res_bgra, np.ndarray)
    assert res_bgra.shape == (40, 40, 4)

    # 4. Grayscale image + BGR image2
    gray = np.full((40, 40), 120, dtype=np.uint8)
    op_gray = ArithmeticAddWeighted({"image2": bgr})
    res_gray = op_gray.compute(gray)
    assert isinstance(res_gray, np.ndarray)
    assert res_gray.shape == (40, 40, 3)


@pytest.mark.parametrize("gray_first", [True, False])
def test_macro_blend_keeps_colour_whichever_branch_is_grayscale(gray_first):
    """Gray + colour blends to the same colour image in either branch order, as the graph compiler expects."""
    bgr = np.zeros((40, 40, 3), dtype=np.uint8)
    bgr[:, :20] = (0, 0, 255)
    bgr[:, 20:] = (255, 0, 0)
    gray = [PipelineStep(type="imageconversions_grayimage", params={})]
    branches = {"left": gray, "right": []} if gray_first else {"left": [], "right": gray}
    step = PipelineStep(type="macro_blend", params={"alpha": 0.5}, branches=branches)

    res = execute_pipeline_array(bgr, [step])

    expected = cv2.addWeighted(
        cv2.cvtColor(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR), 0.5, bgr, 0.5, 0
    )
    np.testing.assert_array_equal(res, expected)


def test_run_sub_pipeline_enforces_memory_limit(monkeypatch):
    """_run_sub_pipeline wraps MemoryLimitExceededException into PipelineExecutionError with step info."""
    orig_check = pipeline_executor.check_memory_limit
    monkeypatch.setattr(pipeline_executor, "check_memory_limit", lambda image: orig_check(image, max_bytes=100))
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    steps = [PipelineStep(block_id="step1", type="filtering_pyramidup", params={})]

    with pytest.raises(PipelineExecutionError) as exc_info:
        pipeline_executor._run_sub_pipeline(steps, img)
    assert exc_info.value.step_id == "step1"
    assert exc_info.value.step_type == "filtering_pyramidup"
    assert "exceeds memory limit" in exc_info.value.user_friendly_message


def test_nested_expand_then_shrink_catches_intermediate_memory_limit(monkeypatch):
    """An intermediate >limit image followed by a shrink step is still caught inside _run_sub_pipeline."""
    from app.utils.image import encode_image_base64

    orig_check = pipeline_executor.check_memory_limit
    monkeypatch.setattr(pipeline_executor, "check_memory_limit", lambda image: orig_check(image, max_bytes=500))

    # 10x10x3 = 300 bytes -> pyramidup -> 20x20x3 = 1200 bytes (> 500) -> pyramiddown -> 10x10x3 = 300 bytes
    img = np.zeros((10, 10, 3), dtype=np.uint8)
    b64 = encode_image_base64(img, "png")
    step = PipelineStep(
        block_id="ifelse1",
        type="macro_if_else",
        params={"metric": "width", "comparator": ">", "threshold": 0},
        branches={
            "then": [
                PipelineStep(block_id="up_big", type="filtering_pyramidup", params={}),
                PipelineStep(block_id="down_small", type="filtering_pyramiddown", params={}),
            ],
            "else": [],
        },
    )

    resp = execute_pipeline(PipelineRequest(image=b64, image_format="png", pipeline=[step]))
    assert resp.success is False
    assert resp.step == 1
    assert resp.error_block_id == "ifelse1"
    assert "exceeds memory limit" in (resp.error or "")
    assert len(resp.step_results) == 1
    assert resp.step_results[0].block_id == "ifelse1"
    assert resp.step_results[0].success is False


def test_macro_blend_oversized_right_branch_caught_before_resize(monkeypatch):
    """An oversized right branch in macro_blend is caught before _execute_macro_blend resizes it to left."""
    from app.utils.image import encode_image_base64

    orig_check = pipeline_executor.check_memory_limit
    monkeypatch.setattr(pipeline_executor, "check_memory_limit", lambda image: orig_check(image, max_bytes=500))

    img = np.zeros((10, 10, 3), dtype=np.uint8)  # 300 bytes
    b64 = encode_image_base64(img, "png")
    step = PipelineStep(
        block_id="blend1",
        type="macro_blend",
        params={"alpha": 0.5, "beta": 0.5},
        branches={
            "left": [],
            "right": [PipelineStep(block_id="right_up", type="filtering_pyramidup", params={})],
        },
    )

    resp = execute_pipeline(PipelineRequest(image=b64, image_format="png", pipeline=[step]))
    assert resp.success is False
    assert resp.step == 1
    assert resp.error_block_id == "blend1"
    assert "exceeds memory limit" in (resp.error or "")
    assert len(resp.step_results) == 1
    assert resp.step_results[0].block_id == "blend1"
    assert resp.step_results[0].success is False


def test_macro_if_else_normalizes_equals_and_handles_null_threshold():
    """'=' matches '==' and threshold=None falls back to 0.0, matching Python export."""
    img = np.full((8, 8, 3), 100, dtype=np.uint8)
    step = PipelineStep(
        type="macro_if_else",
        params={"metric": "mean_brightness", "comparator": " = ", "threshold": 100},
        branches={
            "then": [PipelineStep(type="imageconversions_invertimage")],
            "else": [],
        },
    )
    expected = InvertImage({}).compute(img)
    np.testing.assert_array_equal(execute_pipeline_array(img, [step]), expected)

    code, _ = export_pipeline_to_python([step])
    script: dict = {}
    exec(code, script)
    np.testing.assert_array_equal(script["run_pipeline"](img.copy()), expected)

    assert pipeline_executor._evaluate_condition(img, {"metric": "width", "comparator": ">", "threshold": None})
    assert not pipeline_executor._evaluate_condition(img, {"metric": "width", "comparator": "<", "threshold": None})


def test_macro_blend_applies_gamma_and_handles_null_weights():
    """macro_blend forwards gamma (matching Python export) and tolerates None alpha/beta/gamma."""
    img = np.full((8, 8, 3), 10, dtype=np.uint8)
    step_gamma = PipelineStep(
        type="macro_blend",
        params={"alpha": 0.5, "beta": 0.5, "gamma": 20.0},
        branches={"left": [], "right": []},
    )
    out = execute_pipeline_array(img, [step_gamma])
    assert int(out[0, 0, 0]) == 30

    code, _ = export_pipeline_to_python([step_gamma])
    script: dict = {}
    exec(code, script)
    np.testing.assert_array_equal(script["run_pipeline"](img.copy()), out)

    step_null = PipelineStep(
        type="macro_blend",
        params={"alpha": None, "beta": None, "gamma": None},
        branches={"left": [], "right": []},
    )
    out_null = execute_pipeline_array(img, [step_null])
    np.testing.assert_array_equal(out_null, img)
