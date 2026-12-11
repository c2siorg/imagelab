import numpy as np
import pytest

from app.operators.geometric.scale_image import ScaleImage


@pytest.mark.parametrize("interp", ["LINEAR", "AREA", "CUBIC", "NEAREST", "LANCZOS4"])
def test_scale_image_interpolation_modes(interp):
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    op = ScaleImage(params={"fx": 1.5, "fy": 1.5, "interpolation": interp})
    result = op.compute(img)
    assert result.shape == (150, 150, 3)


def test_scale_image_default_interpolation():
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    op = ScaleImage(params={"fx": 2, "fy": 2})
    result = op.compute(img)
    assert result.shape == (200, 200, 3)


def test_scale_image_interpolation_case_insensitive():
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    op = ScaleImage(params={"fx": 1, "fy": 1, "interpolation": "linear"})
    result = op.compute(img)
    assert result.shape == (100, 100, 3)


def test_scale_image_invalid_interpolation_raises():
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    op = ScaleImage(params={"fx": 1, "fy": 1, "interpolation": "BICUBIC"})
    with pytest.raises(ValueError, match="Unknown interpolation"):
        op.compute(img)


def test_scale_image_single_channel_3d_preserves_shape():
    img = np.ones((50, 40, 1), dtype=np.uint8) * 100
    op = ScaleImage(params={"fx": 2.0, "fy": 0.5})
    result = op.compute(img)
    assert result.shape == (25, 80, 1)


def test_scale_exporter_single_channel_3d_without_numpy():
    import cv2

    from app.services.python_exporter.templates import OPERATOR_TEMPLATES

    hw1 = np.full((16, 20, 1), 100, dtype=np.uint8)
    lines, needs_np = OPERATOR_TEMPLATES["geometric_scaleimage"]({"fx": 2.0, "fy": 0.5}, "img")
    assert needs_np is False
    scope = {"cv2": cv2, "img": hw1.copy()}
    exec("\n".join(lines), scope)
    assert scope["img"].shape == (8, 40, 1)
