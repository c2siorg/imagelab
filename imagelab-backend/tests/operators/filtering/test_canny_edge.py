"""Tests for the Canny edge detection operator."""

import cv2
import numpy as np
import pytest

from app.operators.filtering.canny_edge import CannyEdge


def _noisy_shapes() -> np.ndarray:
    """Blurred shapes with mild noise, so a too-low threshold turns the noise into edges."""
    image = np.full((120, 160), 120, dtype=np.uint8)
    cv2.rectangle(image, (20, 20), (90, 90), 200, -1)
    cv2.circle(image, (125, 60), 22, 40, -1)
    image = cv2.GaussianBlur(image, (5, 5), 0)
    noise = np.random.default_rng(0).normal(0, 4, image.shape)
    return np.clip(image + noise, 0, 255).astype(np.uint8)


@pytest.mark.parametrize(("aperture", "threshold"), [(5, 1000), (7, 5000)])
def test_thresholds_above_255_are_used(aperture, threshold):
    gray = _noisy_shapes()
    params = {"threshold1": threshold, "threshold2": 2 * threshold, "apertureSize": str(aperture)}
    result = CannyEdge(params).compute(gray)

    expected = cv2.Canny(gray, threshold, 2 * threshold, apertureSize=aperture)
    np.testing.assert_array_equal(result[:, :, 0], expected)

    capped = CannyEdge({"threshold1": 255, "threshold2": 255, "apertureSize": str(aperture)}).compute(gray)
    assert (result > 0).mean() < (capped > 0).mean() / 5


def test_negative_thresholds_are_clamped_to_zero():
    gray = _noisy_shapes()
    result = CannyEdge({"threshold1": -10, "threshold2": -5}).compute(gray)
    np.testing.assert_array_equal(result[:, :, 0], cv2.Canny(gray, 0, 0, apertureSize=3))


@pytest.mark.parametrize("bad_aperture", ["1", "4", "9", -3])
def test_canny_exporter_falls_back_on_invalid_aperture(bad_aperture):
    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    gray = _noisy_shapes()
    params = {"threshold1": 50, "threshold2": 150, "apertureSize": bad_aperture}
    expected = CannyEdge(params).compute(gray.copy())
    lines, _ = OPERATOR_TEMPLATES["filtering_cannyedge"](params, "img")
    scope = {"cv2": cv2, "np": np, "img": gray.copy()}
    exec("\n".join(lines), scope)
    np.testing.assert_array_equal(scope["img"], expected)
