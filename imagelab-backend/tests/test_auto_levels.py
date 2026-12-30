import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.registry import OPERATOR_REGISTRY
from app.operators.restoration.auto_levels import AutoLevels
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


def _low_contrast_bgr() -> np.ndarray:
    rng = np.random.default_rng(7)
    return rng.integers(80, 140, (48, 64, 3), dtype=np.uint8)


def test_auto_levels_registered():
    assert OPERATOR_REGISTRY["restoration_autolevels"] is AutoLevels


@pytest.mark.parametrize("mode", ["PER_CHANNEL", "LUMINANCE"])
def test_auto_levels_expands_dynamic_range_and_matches_exporter(mode):
    img = _low_contrast_bgr()
    params = {"clipPercent": 1.0, "mode": mode}
    op = AutoLevels(params)
    result = op.compute(img.copy())
    assert result.shape == img.shape
    assert result.dtype == np.uint8
    assert int(result.min()) < int(img.min())
    assert int(result.max()) > int(img.max())

    code, unsupported = export_pipeline_to_python([PipelineStep(type="restoration_autolevels", params=params)])
    assert unsupported == []
    exported = _run_exported_pipeline(code, img.copy())
    np.testing.assert_array_equal(exported, result)


def test_auto_levels_preserves_2d_hw1_bgra_and_flat_channel():
    gray_2d = np.linspace(60, 180, 32 * 40, dtype=np.uint8).reshape(32, 40)
    res_2d = AutoLevels({"clipPercent": 0.0}).compute(gray_2d)
    assert res_2d.shape == (32, 40)
    assert int(res_2d.min()) == 0
    assert int(res_2d.max()) == 255

    res_hw1 = AutoLevels({"clipPercent": 0.0}).compute(gray_2d[:, :, np.newaxis])
    assert res_hw1.shape == (32, 40, 1)
    np.testing.assert_array_equal(res_hw1[:, :, 0], res_2d)

    bgra = np.dstack((_low_contrast_bgr(), np.full((48, 64), 123, dtype=np.uint8)))
    res_bgra = AutoLevels({"clipPercent": 1.0}).compute(bgra)
    assert res_bgra.shape == (48, 64, 4)
    np.testing.assert_array_equal(res_bgra[:, :, 3], bgra[:, :, 3])

    flat = np.full((16, 16, 3), 100, dtype=np.uint8)
    np.testing.assert_array_equal(AutoLevels({}).compute(flat), flat)


def test_auto_levels_invalid_inputs_raise():
    with pytest.raises(ValueError, match="invalid or empty"):
        AutoLevels({}).compute(np.array([], dtype=np.uint8))

    with pytest.raises(ValueError, match="uint8"):
        AutoLevels({}).compute(np.zeros((16, 16, 3), dtype=np.float32))
