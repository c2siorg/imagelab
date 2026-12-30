import numpy as np
import pytest

from app.operators.geometric.resize_image import ResizeImage


def test_resize_explicit_dimensions():
    # 10x10 image (height=10, width=10)
    image = np.zeros((10, 10, 3), dtype=np.uint8)

    op = ResizeImage(params={"width": 20, "height": 30, "interpolation": "LINEAR"})

    result = op.compute(image)
    assert result.shape == (30, 20, 3), "Image should be resized to w=20, h=30 (producing shape 30x20x3)"


def test_resize_noop_missing_params():
    image = np.zeros((15, 25, 3), dtype=np.uint8)

    op = ResizeImage(params={})

    result = op.compute(image)
    assert result.shape == (15, 25, 3), "Missing parameters should result in original dimensions (no-op)"


def test_resize_invalid_params():
    image = np.zeros((15, 25, 3), dtype=np.uint8)

    op = ResizeImage(params={"width": -5, "height": 40})

    result = op.compute(image)
    assert result.shape == (40, 25, 3), "Invalid axis parameters should independently fallback to original length"


def test_resize_interpolation_methods():
    image = np.zeros((10, 10, 3), dtype=np.uint8)

    for method in ["LINEAR", "AREA", "CUBIC", "NEAREST", "LANCZOS4"]:
        op = ResizeImage(params={"width": 15, "height": 15, "interpolation": method})
        result = op.compute(image)
        assert result.shape == (15, 15, 3), f"{method} interpolation produced incorrect shape"


def test_resize_zero_dimension_fallback():
    image = np.zeros((15, 25, 3), dtype=np.uint8)

    op = ResizeImage(params={"width": 0, "height": 0})

    result = op.compute(image)
    assert result.shape == (15, 25, 3), "Zero dimensions should fall back to original"


def test_resize_image_single_channel_3d_preserves_shape():
    img = np.ones((40, 60, 1), dtype=np.uint8) * 75
    op = ResizeImage(params={"width": 30, "height": 20})
    result = op.compute(img)
    assert result.shape == (20, 30, 1)


def test_resize_partial_zero_dimension():
    image = np.zeros((15, 25, 3), dtype=np.uint8)

    op = ResizeImage(params={"width": 0, "height": 30})

    result = op.compute(image)
    assert result.shape == (30, 25, 3), "Zero width falls back; valid height applies"


def test_resize_unknown_interpolation_defaults_to_linear():
    image = np.zeros((10, 10, 3), dtype=np.uint8)

    op = ResizeImage(params={"width": 20, "height": 20, "interpolation": "BILINEAR"})

    result = op.compute(image)  # Should not raise; falls back to LINEAR
    assert result.shape == (20, 20, 3)


def test_resize_grayscale_image():
    image = np.zeros((10, 10), dtype=np.uint8)  # 2D grayscale

    op = ResizeImage(params={"width": 20, "height": 30})

    result = op.compute(image)
    assert result.shape == (30, 20), "Grayscale image should resize correctly"


def test_resize_exporter_single_channel_3d_without_numpy():
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    hw1 = np.full((16, 20, 1), 75, dtype=np.uint8)
    lines, needs_np = OPERATOR_TEMPLATES["geometric_resizeimage"]({"width": 30, "height": 20}, "img")
    assert needs_np is False
    scope = {"cv2": cv2, "img": hw1.copy()}
    exec("\n".join(lines), scope)
    assert scope["img"].shape == (20, 30, 1)


@pytest.mark.parametrize(
    "params",
    [{}, {"width": 0, "height": 30}, {"width": -5, "height": 20}, {"width": 25, "height": 0}],
)
def test_resize_exporter_falls_back_to_original_dims(params):
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    img = np.full((15, 25, 3), 90, dtype=np.uint8)
    expected = ResizeImage(params=params).compute(img.copy())
    lines, needs_np = OPERATOR_TEMPLATES["geometric_resizeimage"](params, "img")
    assert needs_np is False
    scope = {"cv2": cv2, "img": img.copy()}
    exec("\n".join(lines), scope)
    assert scope["img"].shape == expected.shape
    np.testing.assert_array_equal(scope["img"], expected)


@pytest.mark.parametrize(
    "bad_width",
    ["inf", "-inf", float("inf"), float("-inf"), "nan", float("nan"), "abc", None, True],
)
def test_resize_nonfinite_or_invalid_width_falls_back_independently(bad_width):
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    img = np.full((15, 25, 3), 90, dtype=np.uint8)
    params = {"width": bad_width, "height": 40}
    result = ResizeImage(params=params).compute(img.copy())
    assert result.shape == (40, 25, 3)

    lines, needs_np = OPERATOR_TEMPLATES["geometric_resizeimage"](params, "img")
    assert needs_np is False
    scope = {"cv2": cv2, "img": img.copy()}
    exec("\n".join(lines), scope)
    np.testing.assert_array_equal(scope["img"], result)


@pytest.mark.parametrize("bad_height", ["inf", "-inf", float("nan"), "bad"])
def test_resize_nonfinite_or_invalid_height_falls_back_independently(bad_height):
    img = np.full((15, 25, 3), 90, dtype=np.uint8)
    result = ResizeImage(params={"width": 35, "height": bad_height}).compute(img.copy())
    assert result.shape == (15, 35, 3)
