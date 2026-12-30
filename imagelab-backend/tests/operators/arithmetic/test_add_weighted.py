import numpy as np
import pytest

from app.operators.arithmetic.add_weighted import ArithmeticAddWeighted


def test_single_channel_3d_preserves_channel_axis():
    """(H, W, 1) input must return (H, W, 1), not be squeezed to 2-D."""
    image = np.full((12, 16, 1), 100, dtype=np.uint8)

    result = ArithmeticAddWeighted({"alpha": 0.6, "beta": 0.4, "gamma": 10.0}).compute(image)

    assert result.shape == (12, 16, 1)
    assert result.dtype == np.uint8
    np.testing.assert_array_equal(result, np.full((12, 16, 1), 110, dtype=np.uint8))


@pytest.mark.parametrize(
    ("image2_shape", "expected_value"),
    [
        (None, 100),  # image2 defaults to a copy of image
        ((12, 16), 150),  # 2-D grayscale
        ((12, 16, 1), 150),  # single-channel 3-D
    ],
)
def test_single_channel_3d_preserves_channel_axis_for_grayscale_inputs(image2_shape, expected_value):
    """Blending two grayscale inputs retains the first input’s channel axis."""
    image = np.full((12, 16, 1), 100, dtype=np.uint8)
    params = {"alpha": 0.5, "beta": 0.5, "gamma": 0.0}
    if image2_shape is not None:
        params["image2"] = np.full(image2_shape, 200, dtype=np.uint8)

    result = ArithmeticAddWeighted(params).compute(image)

    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, np.full((12, 16, 1), expected_value, dtype=np.uint8))


@pytest.mark.parametrize(
    ("image_shape", "image2_shape", "expected_shape"),
    [
        ((12, 16, 1), (12, 16, 3), (12, 16, 3)),
        ((12, 16, 1), (12, 16, 4), (12, 16, 4)),
        ((12, 16), (12, 16), (12, 16)),
        ((12, 16), (12, 16, 1), (12, 16)),
        ((12, 16, 3), (12, 16, 1), (12, 16, 3)),
        ((12, 16, 4), (12, 16), (12, 16, 4)),
    ],
)
def test_other_channel_layouts_keep_their_shapes(image_shape, image2_shape, expected_shape):
    """The singleton-axis restoration must not change 2-D, BGR or BGRA outputs."""
    image = np.full(image_shape, 100, dtype=np.uint8)
    image2 = np.full(image2_shape, 200, dtype=np.uint8)

    result = ArithmeticAddWeighted({"image2": image2}).compute(image)

    assert result.shape == expected_shape


def test_single_channel_3d_with_mismatched_image2_size_preserves_channel_axis():
    """image2 is resized to match the input without dropping the singleton axis."""
    image = np.full((12, 16, 1), 100, dtype=np.uint8)
    image2 = np.full((6, 8, 1), 200, dtype=np.uint8)

    result = ArithmeticAddWeighted({"image2": image2}).compute(image)

    assert result.shape == (12, 16, 1)
    np.testing.assert_array_equal(result, np.full((12, 16, 1), 150, dtype=np.uint8))
