import cv2
import numpy as np
import pytest

from app.operators.filtering.bilateral_filter import BilateralFilter
from app.operators.filtering.box_filter import BoxFilter
from app.operators.filtering.dilation import Dilation
from app.operators.filtering.erosion import Erosion
from app.operators.filtering.laplacian import Laplacian
from app.operators.filtering.morphological import Morphological
from app.operators.filtering.pyramid_down import PyramidDown
from app.operators.filtering.pyramid_up import PyramidUp
from app.operators.filtering.sharpen import Sharpen


@pytest.fixture
def color_image():
    return np.random.randint(0, 256, (100, 100, 3), dtype=np.uint8)


@pytest.fixture
def grayscale_image():
    return np.random.randint(0, 256, (100, 100), dtype=np.uint8)


@pytest.fixture
def rgba_image():
    return np.random.randint(0, 256, (100, 100, 4), dtype=np.uint8)


# BilateralFilter


class TestBilateralFilter:
    def test_default_params_output_shape(self, color_image):
        result = BilateralFilter({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_custom_params_output_shape(self, color_image):
        result = BilateralFilter({"filterSize": 9, "sigmaColor": 50, "sigmaSpace": 50}).compute(color_image)
        assert result.shape == color_image.shape

    def test_grayscale_input(self, grayscale_image):
        result = BilateralFilter({}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_rgba_input_preserves_alpha(self, rgba_image):
        result = BilateralFilter({}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])

    def test_single_channel_3d_input_preserves_shape(self):
        img_hw1 = np.ones((20, 20, 1), dtype=np.uint8) * 128
        result = BilateralFilter({}).compute(img_hw1)
        assert result.shape == (20, 20, 1)

    def test_output_is_uint8(self, color_image):
        result = BilateralFilter({}).compute(color_image)
        assert result.dtype == np.uint8

    @pytest.mark.parametrize("param", ["sigmaColor", "sigmaSpace"])
    @pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
    def test_non_finite_sigma_raises_value_error(self, color_image, param, value):
        with pytest.raises(ValueError, match="finite"):
            BilateralFilter({param: value}).compute(color_image)

    def test_filter_size_at_max_is_accepted(self, color_image):
        result = BilateralFilter({"filterSize": 31}).compute(color_image)
        assert result.shape == color_image.shape

    def test_filter_size_above_max_raises_value_error(self, color_image):
        with pytest.raises(ValueError, match="'filterSize' must be at most 31, got 32"):
            BilateralFilter({"filterSize": 32}).compute(color_image)


# BoxFilter


class TestBoxFilter:
    def test_kernel_size_at_max_is_accepted(self, color_image):
        result = BoxFilter({"width": 99, "height": 99}).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("name", ["width", "height"])
    @pytest.mark.parametrize("size", [100, 100_001])
    def test_kernel_size_above_max_raises_value_error(self, color_image, name, size):
        with pytest.raises(ValueError, match=f"'{name}' must be at most 99, got {size}"):
            BoxFilter({name: size}).compute(color_image)

    def test_default_params_output_shape(self, color_image):
        result = BoxFilter({"depth": -1}).compute(color_image)
        assert result.shape == color_image.shape

    def test_custom_params_output_shape(self, color_image):
        result = BoxFilter({"width": 10, "height": 10, "depth": -1}).compute(color_image)
        assert result.shape == color_image.shape

    def test_grayscale_input(self, grayscale_image):
        result = BoxFilter({"width": 5, "height": 5, "depth": -1}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_custom_anchor_point(self, color_image):
        result = BoxFilter({"width": 5, "height": 5, "depth": -1, "point_x": 0, "point_y": 0}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = BoxFilter({"depth": -1}).compute(color_image)
        assert result.dtype == np.uint8

    def test_asymmetric_kernel_uses_width_height_convention(self):
        image = np.arange(75, dtype=np.uint8).reshape(5, 5, 3)
        width, height = 1, 5

        result = BoxFilter({"width": width, "height": height, "depth": -1}).compute(image)
        expected = cv2.boxFilter(
            image,
            -1,
            (width, height),
            anchor=(-1, -1),
            normalize=True,
            borderType=cv2.BORDER_DEFAULT,
        )

        np.testing.assert_array_equal(result, expected)

    def test_default_depth_preserves_uint8_dtype(self, color_image):
        # No depth param — should default to -1 (same as input), not cv2.CV_32F.
        # cv2.CV_32F == 5 was the previous default; it produces float32 output
        # that cv2.imencode refuses to encode.
        result = BoxFilter({}).compute(color_image)
        assert result.dtype == np.uint8

    @pytest.mark.parametrize("param", ["width", "height"])
    @pytest.mark.parametrize("value", [0, -3])
    def test_non_positive_kernel_size_raises_value_error(self, color_image, param, value):
        with pytest.raises(ValueError, match=f"'{param}' must be a positive integer"):
            BoxFilter({"width": 5, "height": 5, param: value}).compute(color_image)

    @pytest.mark.parametrize(("param", "value"), [("point_x", 5), ("point_y", 7), ("point_x", -2), ("point_y", -5)])
    def test_anchor_outside_kernel_raises_value_error(self, color_image, param, value):
        with pytest.raises(ValueError, match=f"'{param}' must be -1 \\(centre\\) or between 0 and 4"):
            BoxFilter({"width": 5, "height": 5, param: value}).compute(color_image)

    @pytest.mark.parametrize(("point_x", "point_y"), [(-1, -1), (0, 0), (4, 2)])
    def test_anchor_inside_kernel_is_accepted(self, color_image, point_x, point_y):
        params = {"width": 5, "height": 3, "point_x": point_x, "point_y": point_y}
        result = BoxFilter(params).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("depth", [-1, 0])
    def test_supported_depth_keeps_uint8_output(self, color_image, depth):
        result = BoxFilter({"width": 5, "height": 5, "depth": depth}).compute(color_image)
        assert result.dtype == np.uint8

    @pytest.mark.parametrize("depth", [1, 2, 5, 6, 7])
    def test_unsupported_depth_raises_value_error(self, color_image, depth):
        with pytest.raises(ValueError, match="'depth' must be -1"):
            BoxFilter({"width": 5, "height": 5, "depth": depth}).compute(color_image)

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.ones((25, 35, 1), dtype=np.uint8) * 128
        result = BoxFilter({"width": 3, "height": 3, "depth": -1}).compute(hw1)
        assert result.shape == (25, 35, 1)

    def test_rgba_input_preserves_alpha(self, rgba_image):
        result = BoxFilter({"width": 5, "height": 5, "depth": -1}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])

    def test_exporter_single_channel_3d_uses_numpy(self):
        from app.services.python_exporter.templates import OPERATOR_TEMPLATES

        hw1 = np.full((16, 20, 1), 128, dtype=np.uint8)
        lines, needs_np = OPERATOR_TEMPLATES["filtering_boxfilter"]({"width": 3, "height": 3, "depth": -1}, "img")
        assert needs_np is True
        scope = {"cv2": cv2, "np": np, "img": hw1.copy()}
        exec("\n".join(lines), scope)
        assert scope["img"].shape == (16, 20, 1)

    @pytest.mark.parametrize(
        "params",
        [
            {"width": 0, "height": -2},
            {"width": 3, "height": 3, "point_x": 10, "point_y": -5},
        ],
    )
    def test_exporter_clamps_kernel_and_anchor(self, color_image, params):
        import cv2

        from app.services.python_exporter.templates import OPERATOR_TEMPLATES

        lines, _ = OPERATOR_TEMPLATES["filtering_boxfilter"](params, "img")
        scope = {"cv2": cv2, "img": color_image.copy()}
        exec("\n".join(lines), scope)
        assert scope["img"].shape == color_image.shape


# Sharpen


class TestSharpen:
    def test_default_params_output_shape(self, color_image):
        result = Sharpen({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_grayscale_input(self, grayscale_image):
        result = Sharpen({}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_zero_strength_returns_original(self, color_image):
        result = Sharpen({"strength": 0.0}).compute(color_image)
        np.testing.assert_array_equal(result, color_image)

    def test_strength_clamped_above_max(self, color_image):
        result = Sharpen({"strength": 5.0}).compute(color_image)
        assert result.shape == color_image.shape

    def test_strength_clamped_below_zero(self, color_image):
        result = Sharpen({"strength": -1.0}).compute(color_image)
        np.testing.assert_array_equal(result, color_image)

    def test_rgba_input_preserves_alpha(self, rgba_image):
        result = Sharpen({}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])

    def test_single_channel_3d_input_preserves_shape(self):
        img_hw1 = np.ones((20, 20, 1), dtype=np.uint8) * 128
        result = Sharpen({}).compute(img_hw1)
        assert result.shape == (20, 20, 1)

    def test_output_is_uint8(self, color_image):
        result = Sharpen({}).compute(color_image)
        assert result.dtype == np.uint8


# Erosion


class TestErosion:
    def test_kernel_size_at_max_is_accepted(self, color_image):
        result = Erosion({"kernelSize": 99}).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("kernel_size", [100, 1001])
    def test_kernel_size_above_max_raises_value_error(self, color_image, kernel_size):
        with pytest.raises(ValueError, match="'kernelSize' must be at most 99"):
            Erosion({"kernelSize": kernel_size}).compute(color_image)

    def test_default_params_output_shape(self, color_image):
        result = Erosion({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_grayscale_input(self, grayscale_image):
        result = Erosion({}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_multiple_iterations(self, color_image):
        result = Erosion({"iteration": 3}).compute(color_image)
        assert result.shape == color_image.shape

    def test_iteration_at_max_is_accepted(self, color_image):
        result = Erosion({"iteration": 100}).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("iteration", [101, 10_000_000])
    def test_iteration_above_max_raises_value_error(self, color_image, iteration):
        with pytest.raises(ValueError, match=f"'iteration' must be at most 100, got {iteration}"):
            Erosion({"iteration": iteration}).compute(color_image)

    def test_output_is_uint8(self, color_image):
        result = Erosion({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_erodes_bright_regions(self):
        image = np.zeros((50, 50, 3), dtype=np.uint8)
        image[20:30, 20:30] = 255
        result = Erosion({}).compute(image)
        assert result.sum() <= image.sum()

    def test_rgba_input_preserves_alpha(self, rgba_image):
        result = Erosion({}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])
        np.testing.assert_array_equal(result[:, :, :3], Erosion({}).compute(rgba_image[:, :, :3]))

    @pytest.mark.parametrize(("param", "value"), [("point_x", 5), ("point_y", 9), ("point_x", -2), ("point_y", -5)])
    def test_anchor_outside_kernel_raises_value_error(self, color_image, param, value):
        with pytest.raises(ValueError, match=f"'{param}' must be -1 \\(centre\\) or between 0 and 4"):
            Erosion({param: value}).compute(color_image)

    @pytest.mark.parametrize(("point_x", "point_y"), [(-1, -1), (0, 0), (4, 4)])
    def test_anchor_inside_kernel_is_accepted(self, color_image, point_x, point_y):
        result = Erosion({"point_x": point_x, "point_y": point_y}).compute(color_image)
        assert result.shape == color_image.shape

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = Erosion({}).compute(hw1)
        assert result.shape == (12, 16, 1)
        assert result.dtype == np.uint8


# Dilation


class TestDilation:
    def test_kernel_size_at_max_is_accepted(self, color_image):
        result = Dilation({"kernelSize": 99}).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("kernel_size", [100, 1001])
    def test_kernel_size_above_max_raises_value_error(self, color_image, kernel_size):
        with pytest.raises(ValueError, match="'kernelSize' must be at most 99"):
            Dilation({"kernelSize": kernel_size}).compute(color_image)

    def test_default_params_output_shape(self, color_image):
        result = Dilation({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_grayscale_input(self, grayscale_image):
        result = Dilation({}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_multiple_iterations(self, color_image):
        result = Dilation({"iteration": 3}).compute(color_image)
        assert result.shape == color_image.shape

    def test_iteration_at_max_is_accepted(self, color_image):
        result = Dilation({"iteration": 100}).compute(color_image)
        assert result.shape == color_image.shape

    @pytest.mark.parametrize("iteration", [101, 10_000_000])
    def test_iteration_above_max_raises_value_error(self, color_image, iteration):
        with pytest.raises(ValueError, match=f"'iteration' must be at most 100, got {iteration}"):
            Dilation({"iteration": iteration}).compute(color_image)

    def test_output_is_uint8(self, color_image):
        result = Dilation({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_dilates_bright_regions(self):
        image = np.zeros((50, 50, 3), dtype=np.uint8)
        image[20:30, 20:30] = 255
        result = Dilation({}).compute(image)
        assert result.sum() >= image.sum()

    def test_rgba_input_preserves_alpha(self, rgba_image):
        result = Dilation({}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])
        np.testing.assert_array_equal(result[:, :, :3], Dilation({}).compute(rgba_image[:, :, :3]))

    @pytest.mark.parametrize(("param", "value"), [("point_x", 5), ("point_y", 9), ("point_x", -2), ("point_y", -5)])
    def test_anchor_outside_kernel_raises_value_error(self, color_image, param, value):
        with pytest.raises(ValueError, match=f"'{param}' must be -1 \\(centre\\) or between 0 and 4"):
            Dilation({param: value}).compute(color_image)

    @pytest.mark.parametrize("step_type", ["filtering_erosion", "filtering_dilation"])
    @pytest.mark.parametrize(("px", "py"), [(10, 0), (-5, 2), (3, 99)])
    def test_exporter_clamps_out_of_bounds_anchor(self, color_image, step_type, px, py):
        import cv2

        from app.services.python_exporter.templates import OPERATOR_TEMPLATES

        lines, _ = OPERATOR_TEMPLATES[step_type]({"kernelSize": 3, "point_x": px, "point_y": py}, "img")
        scope = {"cv2": cv2, "img": color_image.copy()}
        exec("\n".join(lines), scope)
        assert scope["img"].shape == color_image.shape

    @pytest.mark.parametrize(("point_x", "point_y"), [(-1, -1), (0, 0), (4, 4)])
    def test_anchor_inside_kernel_is_accepted(self, color_image, point_x, point_y):
        result = Dilation({"point_x": point_x, "point_y": point_y}).compute(color_image)
        assert result.shape == color_image.shape

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = Dilation({}).compute(hw1)
        assert result.shape == (12, 16, 1)
        assert result.dtype == np.uint8


# Morphological


class TestMorphological:
    @pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
    def test_all_types_output_shape(self, color_image, morph_type):
        result = Morphological({"type": morph_type}).compute(color_image)
        assert result.shape[:2] == color_image.shape[:2]

    def test_default_type_output_shape(self, color_image):
        result = Morphological({}).compute(color_image)
        assert result.shape[:2] == color_image.shape[:2]

    def test_grayscale_input(self, grayscale_image):
        result = Morphological({"type": "OPEN"}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    @pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
    def test_rgba_input_preserves_alpha(self, rgba_image, morph_type):
        result = Morphological({"type": morph_type}).compute(rgba_image)
        assert result.shape == rgba_image.shape
        np.testing.assert_array_equal(result[:, :, 3], rgba_image[:, :, 3])

    @pytest.mark.parametrize("morph_type", ["OPEN", "CLOSE", "GRADIENT", "TOPHAT", "BLACKHAT"])
    def test_single_channel_3d_input_preserves_shape(self, morph_type):
        img_hw1 = np.ones((20, 20, 1), dtype=np.uint8) * 128
        result = Morphological({"type": morph_type}).compute(img_hw1)
        assert result.shape == (20, 20, 1)

    def test_output_is_uint8(self, color_image):
        result = Morphological({"type": "OPEN"}).compute(color_image)
        assert result.dtype == np.uint8


# PyramidUp


class TestPyramidUp:
    def test_output_shape_doubled(self, color_image):
        result = PyramidUp({}).compute(color_image)
        assert result.shape[0] == color_image.shape[0] * 2
        assert result.shape[1] == color_image.shape[1] * 2

    def test_grayscale_input(self, grayscale_image):
        result = PyramidUp({}).compute(grayscale_image)
        assert result.shape[0] == grayscale_image.shape[0] * 2
        assert result.shape[1] == grayscale_image.shape[1] * 2

    def test_output_is_uint8(self, color_image):
        result = PyramidUp({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = PyramidUp({}).compute(hw1)
        assert result.shape == (24, 32, 1)
        assert result.dtype == np.uint8


# PyramidDown


class TestPyramidDown:
    def test_output_shape_halved(self, color_image):
        result = PyramidDown({}).compute(color_image)
        assert result.shape[0] == color_image.shape[0] // 2
        assert result.shape[1] == color_image.shape[1] // 2

    def test_grayscale_input(self, grayscale_image):
        result = PyramidDown({}).compute(grayscale_image)
        assert result.shape[0] == grayscale_image.shape[0] // 2
        assert result.shape[1] == grayscale_image.shape[1] // 2

    def test_output_is_uint8(self, color_image):
        result = PyramidDown({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_single_channel_3d_preserves_shape(self):
        hw1 = np.full((12, 16, 1), 128, dtype=np.uint8)
        result = PyramidDown({}).compute(hw1)
        assert result.shape == (6, 8, 1)
        assert result.dtype == np.uint8


# Laplacian


class TestLaplacian:
    def test_default_params_output_shape(self, color_image):
        result = Laplacian({}).compute(color_image)
        assert result.shape[:2] == color_image.shape[:2]

    def test_grayscale_input(self, grayscale_image):
        result = Laplacian({}).compute(grayscale_image)
        assert result.shape == grayscale_image.shape

    def test_rgba_input_handled(self, rgba_image):
        result = Laplacian({}).compute(rgba_image)
        assert result.shape[:2] == rgba_image.shape[:2]

    def test_output_is_uint8(self, color_image):
        result = Laplacian({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_custom_ksize(self, color_image):
        result = Laplacian({"ksize": 3}).compute(color_image)
        assert result.shape[:2] == color_image.shape[:2]

    def test_detects_edges(self):
        # Flat image should produce near-zero Laplacian response
        flat = np.ones((50, 50, 3), dtype=np.uint8) * 128
        result = Laplacian({}).compute(flat)
        assert result.sum() == 0

    def test_edge_image_produces_nonzero_response(self):
        # Image with sharp edge should produce nonzero response
        edge_image = np.zeros((50, 50, 3), dtype=np.uint8)
        edge_image[:, 25:] = 255
        result = Laplacian({}).compute(edge_image)
        assert result.sum() > 0

    @pytest.mark.parametrize("ksize", [1, 3, 5, 7])
    def test_valid_ksize_values_accepted(self, color_image, ksize):
        result = Laplacian({"ksize": ksize}).compute(color_image)
        assert result.shape == color_image.shape[:2]
        assert result.dtype == np.uint8

    @pytest.mark.parametrize("ksize", [0, -1, 2, 4, 9, 3.5, True, False, "bad"])
    def test_invalid_ksize_raises_value_error(self, ksize):
        with pytest.raises(ValueError, match="ksize"):
            Laplacian({"ksize": ksize})
