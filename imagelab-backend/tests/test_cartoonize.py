import cv2
import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.filtering.cartoonize import CartoonizeFilter
from app.operators.registry import OPERATOR_REGISTRY
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


def _sample_bgr() -> np.ndarray:
    img = np.full((48, 64, 3), 180, dtype=np.uint8)
    cv2.rectangle(img, (12, 12), (40, 36), (40, 90, 220), -1)
    return img


def test_cartoonize_registered():
    assert OPERATOR_REGISTRY["filtering_cartoonize"] is CartoonizeFilter


def test_cartoonize_preserves_shapes_and_matches_exporter():
    params = {"bilateralPasses": 2, "edgeBlockSize": 9, "edgeC": 5, "medianKsize": 5}
    bgr = _sample_bgr()
    res_bgr = CartoonizeFilter(params).compute(bgr.copy())
    assert res_bgr.shape == bgr.shape
    assert res_bgr.dtype == np.uint8

    code, unsupported = export_pipeline_to_python([PipelineStep(type="filtering_cartoonize", params=params)])
    assert unsupported == []
    exported = _run_exported_pipeline(code, bgr.copy())
    np.testing.assert_array_equal(exported, res_bgr)

    gray_2d = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    res_2d = CartoonizeFilter(params).compute(gray_2d)
    assert res_2d.shape == gray_2d.shape

    res_hw1 = CartoonizeFilter(params).compute(gray_2d[:, :, np.newaxis])
    assert res_hw1.shape == (48, 64, 1)
    np.testing.assert_array_equal(res_hw1[:, :, 0], res_2d)

    bgra = np.dstack((bgr, np.full((48, 64), 200, dtype=np.uint8)))
    res_bgra = CartoonizeFilter(params).compute(bgra)
    assert res_bgra.shape == bgra.shape
    np.testing.assert_array_equal(res_bgra[:, :, 3], bgra[:, :, 3])


def test_cartoonize_invalid_inputs_raise():
    with pytest.raises(ValueError, match="invalid or empty"):
        CartoonizeFilter({}).compute(np.array([], dtype=np.uint8))

    with pytest.raises(ValueError, match="uint8"):
        CartoonizeFilter({}).compute(np.zeros((16, 16, 3), dtype=np.float32))
