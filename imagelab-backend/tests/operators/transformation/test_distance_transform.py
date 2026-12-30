import cv2
import numpy as np
import pytest

from app.operators.transformation.distance_transform import DistanceTransform
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _make_foreground_image() -> np.ndarray:
    img = np.zeros((32, 48), dtype=np.uint8)
    img[6:26, 8:40] = 255
    return img


def _run_exported(params: dict, image: np.ndarray) -> np.ndarray:
    code, warnings = export_pipeline_to_python([PipelineStep(type="transformation_distance", params=params)])
    assert warnings == []
    ns: dict = {}
    exec(compile(code, "<exported>", "exec"), ns)
    return ns["run_pipeline"](image.copy())


@pytest.mark.parametrize("mask_size", ["5.0", "3.0", "abc", None, "inf", "-inf", float("nan"), True, 9])
def test_mask_size_invalid_or_float_string_matches_exporter(mask_size):
    img = _make_foreground_image()
    params = {"type": "DIST_L2", "maskSize": mask_size}
    result = DistanceTransform(params).compute(img)
    expected = _run_exported(params, img)
    assert result.shape == img.shape
    assert result.dtype == np.uint8
    np.testing.assert_array_equal(result, expected)


def test_mask_size_3_float_string_uses_mask_3():
    img = _make_foreground_image()
    expected = DistanceTransform({"type": "DIST_L2", "maskSize": 3}).compute(img)
    actual = DistanceTransform({"type": "DIST_L2", "maskSize": "3.0"}).compute(img)
    np.testing.assert_array_equal(actual, expected)


@pytest.mark.parametrize("dist_type", ["dist_c", "dist_l1", "dist_l2", "DIST_C", "DIST_L1", "DIST_L2"])
def test_type_case_insensitive_and_matches_exporter(dist_type):
    img = _make_foreground_image()
    params = {"type": dist_type, "maskSize": 5}
    result = DistanceTransform(params).compute(img)
    expected = _run_exported(params, img)
    assert result.max() == 255
    assert result.min() == 0
    np.testing.assert_array_equal(result, expected)


def test_preserves_distance_metric_difference_for_lowercase_dist_c():
    # A circle makes Chebyshev (DIST_C) and Euclidean (DIST_L2) metrics differ off-axis
    img = np.zeros((48, 48), dtype=np.uint8)
    cv2.circle(img, (24, 24), 16, 255, -1)
    lower = DistanceTransform({"type": "dist_c", "maskSize": 5}).compute(img)
    upper = DistanceTransform({"type": "DIST_C", "maskSize": 5}).compute(img)
    l2 = DistanceTransform({"type": "DIST_L2", "maskSize": 5}).compute(img)
    np.testing.assert_array_equal(lower, upper)
    assert not np.array_equal(lower, l2)


def test_channel_layouts_return_single_channel_distance_map():
    gray = _make_foreground_image()
    expected = DistanceTransform({"type": "DIST_L2", "maskSize": 5}).compute(gray)
    bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    bgra = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGRA)
    gray_3d = gray[:, :, np.newaxis]

    for src in (bgr, bgra, gray_3d):
        out = DistanceTransform({"type": "DIST_L2", "maskSize": 5}).compute(src)
        assert out.shape == gray.shape
        np.testing.assert_array_equal(out, expected)
