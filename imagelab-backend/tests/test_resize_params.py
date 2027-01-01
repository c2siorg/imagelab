import numpy as np
import pytest

from app.operators.geometric.resize_image import ResizeImage


@pytest.mark.parametrize("bad_dim", [float("inf"), float("-inf"), "inf", float("nan"), True, "bad"])
def test_resize_non_finite_and_invalid_dimensions_fallback_per_axis(bad_dim):
    img = np.full((24, 32, 3), 120, dtype=np.uint8)
    result = ResizeImage({"width": bad_dim, "height": 12}).compute(img)
    assert result.shape == (12, 32, 3)

    result_both = ResizeImage({"width": bad_dim, "height": bad_dim}).compute(img)
    assert result_both.shape == (24, 32, 3)
