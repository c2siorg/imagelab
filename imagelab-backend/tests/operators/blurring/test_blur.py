import cv2
import numpy as np
import pytest

from app.operators.blurring.blur import Blur


@pytest.fixture
def image():
    """A small solid-colour image reused across all Blur tests."""
    return np.full((5, 5, 3), 128, dtype=np.uint8)


class TestBlurValidInput:
    def test_default_params_produce_output(self, image):
        result = Blur({}).compute(image)
        assert result.shape == image.shape
        assert result.dtype == image.dtype

    def test_explicit_valid_dimensions(self, image):
        result = Blur({"widthSize": 3, "heightSize": 3}).compute(image)
        assert result.shape == image.shape

    def test_even_kernel_sizes_are_accepted(self, image):
        # Plain blur supports any positive integer, including even values
        result = Blur({"widthSize": 2, "heightSize": 4}).compute(image)
        assert result.shape == image.shape

    def test_width_one_is_valid(self, image):
        result = Blur({"widthSize": 1, "heightSize": 1}).compute(image)
        assert result.shape == image.shape

    def test_non_square_kernel_correct_axis(self):
        """Regression test: widthSize=1, heightSize=5 must produce the same result
        as cv2.blur(src, (1, 5)) — width=1 (no horizontal spread), height=5
        (vertical blur).  Before the (height, width) → (width, height) fix the
        tuple was transposed, silently applying the wrong-axis blur.
        """
        src = np.arange(75, dtype=np.uint8).reshape(5, 5, 3)
        result = Blur({"widthSize": 1, "heightSize": 5}).compute(src)
        expected = cv2.blur(src, (1, 5), anchor=(-1, -1), borderType=cv2.BORDER_DEFAULT)
        np.testing.assert_array_equal(result, expected)


class TestBlurInvalidInput:
    @pytest.mark.parametrize("bad_width", [0, -1, -10])
    def test_non_positive_width_raises(self, image, bad_width):
        with pytest.raises(ValueError, match="'widthSize'"):
            Blur({"widthSize": bad_width, "heightSize": 3}).compute(image)

    @pytest.mark.parametrize("bad_height", [0, -1, -10])
    def test_non_positive_height_raises(self, image, bad_height):
        with pytest.raises(ValueError, match="'heightSize'"):
            Blur({"widthSize": 3, "heightSize": bad_height}).compute(image)

    def test_error_message_is_user_friendly(self, image):
        with pytest.raises(ValueError, match="positive integer"):
            Blur({"widthSize": 0}).compute(image)

    @pytest.mark.parametrize(("param", "value"), [("pointX", 10), ("pointY", 10), ("pointX", -2)])
    def test_anchor_outside_kernel_raises_value_error(self, image, param, value):
        params = {"widthSize": 3, "heightSize": 3, param: value}
        with pytest.raises(ValueError, match=f"'{param}'"):
            Blur(params).compute(image)

    def test_kernel_size_at_max_is_accepted(self, image):
        result = Blur({"widthSize": 99, "heightSize": 99}).compute(image)
        assert result.shape == image.shape

    @pytest.mark.parametrize("name", ["widthSize", "heightSize"])
    @pytest.mark.parametrize("size", [100, 100_001])
    def test_kernel_size_above_max_raises_value_error(self, image, name, size):
        with pytest.raises(ValueError, match=f"'{name}' must be at most 99, got {size}"):
            Blur({name: size}).compute(image)


class TestBlurAnchor:
    @pytest.mark.parametrize(("point_x", "point_y"), [(-1, -1), (0, 0), (2, 1)])
    def test_anchor_inside_kernel_is_accepted(self, image, point_x, point_y):
        result = Blur({"widthSize": 3, "heightSize": 2, "pointX": point_x, "pointY": point_y}).compute(image)
        assert result.shape == image.shape

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = Blur({"widthSize": 3, "heightSize": 3}).compute(hw1)
        assert result.shape == (12, 16, 1)
        assert result.dtype == np.uint8

    @pytest.mark.parametrize(
        "params",
        [
            {"widthSize": 0, "heightSize": -2},
            {"widthSize": 3, "heightSize": 3, "pointX": 10, "pointY": -5},
        ],
    )
    def test_exporter_clamps_kernel_and_anchor(self, image, params):
        import cv2

        from app.services.python_exporter.templates import OPERATOR_TEMPLATES

        lines, _ = OPERATOR_TEMPLATES["blurring_applyblur"](params, "img")
        scope = {"cv2": cv2, "img": image.copy()}
        exec("\n".join(lines), scope)
        assert scope["img"].shape == image.shape
