import numpy as np
import pytest

from app.operators.blurring.median_blur import MedianBlur


@pytest.fixture
def image():
    """A small solid-colour image reused across all MedianBlur tests."""
    return np.full((5, 5, 3), 128, dtype=np.uint8)


class TestMedianBlurValidInput:
    def test_default_params_produce_output(self, image):
        result = MedianBlur({}).compute(image)
        assert result.shape == image.shape
        assert result.dtype == image.dtype

    @pytest.mark.parametrize("size", [3, 5, 7, 9])
    def test_valid_odd_kernel_sizes(self, image, size):
        result = MedianBlur({"kernelSize": size}).compute(image)
        assert result.shape == image.shape

    def test_largest_kernel_size(self):
        """255 is the largest accepted size; a black/white edge must come back unchanged."""
        edge = np.zeros((300, 300, 3), dtype=np.uint8)
        edge[:, 150:] = 255
        result = MedianBlur({"kernelSize": 255}).compute(edge)
        np.testing.assert_array_equal(result, edge)

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = MedianBlur({"kernelSize": 3}).compute(hw1)
        assert result.shape == (12, 16, 1)
        assert result.dtype == np.uint8


class TestMedianBlurInvalidInput:
    @pytest.mark.parametrize("bad_size", [2, 4, 6, 100])
    def test_even_kernel_size_raises(self, image, bad_size):
        with pytest.raises(ValueError, match="'kernelSize'"):
            MedianBlur({"kernelSize": bad_size}).compute(image)

    @pytest.mark.parametrize("bad_size", [1, 0, -1, -5])
    def test_kernel_size_below_minimum_raises(self, image, bad_size):
        """Values < 3 are invalid; the error message must reference the minimum."""
        with pytest.raises(ValueError, match=">= 3"):
            MedianBlur({"kernelSize": bad_size}).compute(image)

    @pytest.mark.parametrize("bad_size", [257, 363])
    def test_kernel_size_above_maximum_raises(self, image, bad_size):
        """OpenCV fails with a raw assertion or returns wrong pixels above 255."""
        with pytest.raises(ValueError, match="<= 255") as exc_info:
            MedianBlur({"kernelSize": bad_size}).compute(image)
        assert "OpenCV" not in str(exc_info.value)

    def test_even_error_suggests_neighbours(self, image):
        with pytest.raises(ValueError, match="3|5"):
            MedianBlur({"kernelSize": 4}).compute(image)

    def test_error_message_is_user_friendly(self, image):
        with pytest.raises(ValueError, match="odd"):
            MedianBlur({"kernelSize": 2}).compute(image)

    def test_no_silent_autofix_for_even_input(self, image):
        # Previously, even values were silently incremented to odd. Now a
        # ValueError must be raised instead of silently accepting the input.
        with pytest.raises(ValueError):
            MedianBlur({"kernelSize": 4}).compute(image)


def test_exporter_default_matches_operator_and_clamps_invalid_kernel():
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    img = np.arange(75, dtype=np.uint8).reshape(5, 5, 3)
    expected = MedianBlur({}).compute(img.copy())
    lines, _ = OPERATOR_TEMPLATES["blurring_applymedianblur"]({}, "img")
    scope = {"cv2": cv2, "np": np, "img": img.copy()}
    exec("\n".join(lines), scope)
    np.testing.assert_array_equal(scope["img"], expected)

    for bad in (-3, 0, 1, 2):
        lines_bad, _ = OPERATOR_TEMPLATES["blurring_applymedianblur"]({"kernelSize": bad}, "img")
        scope_bad = {"cv2": cv2, "np": np, "img": img.copy()}
        exec("\n".join(lines_bad), scope_bad)
        assert scope_bad["img"].shape == img.shape
