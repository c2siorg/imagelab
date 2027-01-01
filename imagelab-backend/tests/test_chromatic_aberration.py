import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.augmentation.chromatic_aberration import ChromaticAberration
from app.operators.registry import OPERATOR_REGISTRY
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


def _sample_bgr() -> np.ndarray:
    img = np.zeros((32, 48, 3), dtype=np.uint8)
    img[10:22, 16:32, :] = 255
    return img


def test_chromatic_aberration_registered():
    assert OPERATOR_REGISTRY["augmentation_chromaticaberration"] is ChromaticAberration


@pytest.mark.parametrize("border_mode", ["REPLICATE", "REFLECT", "CONSTANT"])
def test_chromatic_aberration_shifts_rb_and_matches_exporter(border_mode):
    img = _sample_bgr()
    params = {"shiftX": 6, "shiftY": 2, "borderMode": border_mode}
    result = ChromaticAberration(params).compute(img.copy())
    assert result.shape == img.shape
    assert result.dtype == np.uint8
    np.testing.assert_array_equal(result[:, :, 1], img[:, :, 1])
    assert not np.array_equal(result[:, :, 0], img[:, :, 0])
    assert not np.array_equal(result[:, :, 2], img[:, :, 2])

    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="augmentation_chromaticaberration", params=params)]
    )
    assert unsupported == []
    exported = _run_exported_pipeline(code, img.copy())
    np.testing.assert_array_equal(exported, result)


def test_chromatic_aberration_preserves_2d_hw1_bgra_and_zero_shift():
    img = _sample_bgr()
    bgra = np.dstack((img, np.full((32, 48), 140, dtype=np.uint8)))
    res_bgra = ChromaticAberration({"shiftX": 4, "shiftY": -2}).compute(bgra)
    assert res_bgra.shape == bgra.shape
    np.testing.assert_array_equal(res_bgra[:, :, 3], bgra[:, :, 3])

    gray_2d = img[:, :, 0]
    np.testing.assert_array_equal(ChromaticAberration({"shiftX": 5}).compute(gray_2d), gray_2d)

    gray_hw1 = gray_2d[:, :, np.newaxis]
    res_hw1 = ChromaticAberration({"shiftX": 5}).compute(gray_hw1)
    assert res_hw1.shape == gray_hw1.shape
    np.testing.assert_array_equal(res_hw1, gray_hw1)

    np.testing.assert_array_equal(ChromaticAberration({"shiftX": 0, "shiftY": 0}).compute(img), img)


def test_chromatic_aberration_invalid_inputs_raise():
    with pytest.raises(ValueError, match="invalid or empty"):
        ChromaticAberration({}).compute(np.array([], dtype=np.uint8))

    with pytest.raises(ValueError, match="uint8"):
        ChromaticAberration({}).compute(np.zeros((16, 16, 3), dtype=np.float32))
