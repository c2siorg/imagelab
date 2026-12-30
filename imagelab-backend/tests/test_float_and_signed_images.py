import base64

import cv2
import numpy as np
import pytest

from app.operators.registry import OPERATOR_REGISTRY
from app.utils.image import decode_base64_image


def _tiff_b64(image: np.ndarray) -> str:
    return base64.b64encode(cv2.imencode(".tiff", image)[1].tobytes()).decode()


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_float_in_0_to_1_is_multiplied_by_255(dtype):
    image = np.array([[0.0, 0.25, 0.5, 1.0]], dtype=dtype)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    np.testing.assert_array_equal(decoded, [[0, 64, 128, 255]])


def test_float_in_0_to_1_keeps_its_brightness():
    # a dark image stays dark instead of being stretched to full range
    image = np.array([[0.1, 0.2]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[26, 51]])


def test_float_outside_0_to_1_is_stretched_from_min_to_max():
    image = np.array([[-2.0, 0.0, 6.0]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[0, 64, 255]])


@pytest.mark.parametrize("dtype", [np.int8, np.int16, np.int32])
def test_signed_int_is_stretched_from_min_to_max(dtype):
    image = np.array([[-100, 0, 100]], dtype=dtype)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    np.testing.assert_array_equal(decoded, [[0, 128, 255]])


def test_nan_and_infinity_take_the_lowest_value():
    image = np.array([[np.nan, 0.5, np.inf, 1.0, -np.inf]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[128, 128, 128, 255, 128]])


def test_all_nan_image_is_black():
    image = np.full((2, 2), np.nan, dtype=np.float32)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    assert (decoded == 0).all()


def test_flat_int_image_is_black():
    image = np.full((2, 2), 40000, dtype=np.int32)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    assert (decoded == 0).all()


def test_float_color_keeps_channels():
    image = np.full((4, 6, 3), 1.0, dtype=np.float32)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    assert decoded.shape == (4, 6, 3)
    assert (decoded == 255).all()


@pytest.mark.parametrize(
    "image",
    [
        np.hstack([np.zeros((8, 4), np.float32), np.ones((8, 4), np.float32)]),
        np.hstack([np.zeros((8, 4), np.int32), np.full((8, 4), 40000, np.int32)]),
    ],
    ids=["float32", "int32"],
)
def test_threshold_of_float_and_int32_images_gives_black_and_white(image):
    decoded = decode_base64_image(_tiff_b64(image))
    result = OPERATOR_REGISTRY["thresholding_applythreshold"]({"thresholdValue": 127, "maxValue": 255}).compute(decoded)
    assert result.dtype == np.uint8
    assert set(np.unique(result)) == {0, 255}


def test_invert_of_float_image_works():
    image = np.array([[0.0, 1.0]], dtype=np.float32)
    decoded = decode_base64_image(_tiff_b64(image))
    result = OPERATOR_REGISTRY["imageconversions_invertimage"]({}).compute(decoded)
    np.testing.assert_array_equal(result, [[255, 0]])


def test_8bit_tiff_is_unchanged():
    image = np.arange(16, dtype=np.uint8).reshape(4, 4)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), image)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_float_alpha_does_not_affect_the_color_range(dtype):
    image = np.array([[[2, 2, 2, 1], [4, 4, 4, 1], [10, 10, 10, 0]]], dtype=dtype)
    decoded = decode_base64_image(_tiff_b64(image))
    assert decoded.dtype == np.uint8
    np.testing.assert_array_equal(decoded, [[[0, 0, 0, 255], [64, 64, 64, 255], [255, 255, 255, 0]]])


def test_float_alpha_in_0_to_1_is_multiplied_by_255():
    image = np.array([[[0, 500, 1000, 0.25], [0, 500, 1000, 0.5]]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image))[:, :, 3], [[64, 128]])


def test_float_alpha_above_1_does_not_darken_the_color():
    image = np.array([[[0, 0.5, 1, 255], [0, 0.5, 1, 0]]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[[0, 128, 255, 255], [0, 128, 255, 0]]])


@pytest.mark.parametrize("dtype", [np.int8, np.int16, np.int32])
def test_signed_int_alpha_is_scaled_from_zero_to_its_own_max(dtype):
    opaque = np.iinfo(dtype).max
    image = np.array([[[-100, 0, 100, opaque], [-100, 0, 100, 0]]], dtype=dtype)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[[0, 128, 255, 255], [0, 128, 255, 0]]])


def test_flat_int_alpha_is_opaque():
    image = np.array([[[0, 500, 1000, 255], [0, 500, 1000, 255]]], dtype=np.int32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image))[:, :, 3], [[255, 255]])


def test_negative_alpha_is_transparent():
    image = np.array([[[0, 500, 1000, -1], [0, 500, 1000, 1]]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image))[:, :, 3], [[0, 255]])


def test_nan_color_takes_the_lowest_color_value_not_alpha():
    image = np.array([[[np.nan, 200, 1000, 1], [200, 200, 1000, 1]]], dtype=np.float32)
    np.testing.assert_array_equal(decode_base64_image(_tiff_b64(image)), [[[0, 0, 255, 255], [0, 0, 255, 255]]])
