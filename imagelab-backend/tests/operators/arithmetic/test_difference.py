import numpy as np
import pytest

from app.operators.arithmetic.difference import ArithmeticDifference


def _difference(image: np.ndarray, second: np.ndarray) -> np.ndarray:
    return ArithmeticDifference({"second_image": second}).compute(image)


def test_identical_images_give_black():
    image = np.random.default_rng(0).integers(0, 256, (16, 24, 3), dtype=np.uint8)

    np.testing.assert_array_equal(_difference(image, image.copy()), np.zeros_like(image))


def test_only_the_changed_area_shows():
    image = np.full((20, 30, 3), 100, dtype=np.uint8)
    second = image.copy()
    second[5:10, 5:15] = 160

    result = _difference(image, second)

    assert (result[5:10, 5:15] == 60).all()
    result[5:10, 5:15] = 0
    assert not result.any()


def test_is_absolute_in_both_directions():
    dark = np.full((8, 8, 3), 40, dtype=np.uint8)
    light = np.full((8, 8, 3), 200, dtype=np.uint8)

    np.testing.assert_array_equal(_difference(dark, light), _difference(light, dark))
    assert (_difference(dark, light) == 160).all()


def test_second_image_is_resized_to_the_first():
    image = np.full((10, 20, 3), 100, dtype=np.uint8)
    second = np.full((40, 80, 3), 30, dtype=np.uint8)

    result = _difference(image, second)

    assert result.shape == (10, 20, 3)
    assert (result == 70).all()


@pytest.mark.parametrize(
    ("image_shape", "second_shape"),
    [
        ((12, 16, 3), (12, 16)),  # color first, gray second
        ((12, 16), (12, 16, 3)),  # gray first, color second
        ((12, 16, 1), (12, 16, 3)),  # single-channel 3-D first
        ((12, 16, 1), (12, 16)),
        ((12, 16), (12, 16, 4)),
    ],
)
def test_output_keeps_the_first_image_layout(image_shape, second_shape):
    image = np.full(image_shape, 100, dtype=np.uint8)
    second = np.full(second_shape, 100, dtype=np.uint8)

    result = _difference(image, second)

    assert result.shape == image_shape
    assert result.dtype == np.uint8
    assert not result.any()


def test_alpha_channel_is_kept_from_the_first_image():
    image = np.dstack([np.full((8, 8, 3), 100, np.uint8), np.full((8, 8), 180, np.uint8)])
    second = np.dstack([np.full((8, 8, 3), 70, np.uint8), np.full((8, 8), 255, np.uint8)])

    result = _difference(image, second)

    assert (result[:, :, :3] == 30).all()
    assert (result[:, :, 3] == 180).all()


def test_missing_second_image_raises():
    with pytest.raises(ValueError, match="needs a second image"):
        ArithmeticDifference({}).compute(np.zeros((4, 4, 3), dtype=np.uint8))


def test_declares_that_it_uses_the_second_image():
    assert ArithmeticDifference.uses_second_image is True
