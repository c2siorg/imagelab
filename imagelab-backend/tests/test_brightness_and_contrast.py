import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.conversions.brightness_and_contrast import BrightnessAndContrast
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


@pytest.mark.parametrize(
    "bad_contrast",
    [float("nan"), float("inf"), float("-inf"), "nan", True],
)
def test_brightness_contrast_non_finite_and_bool_contrast_defaults_to_one(bad_contrast):
    img = np.full((16, 16, 3), 100, dtype=np.uint8)
    result = BrightnessAndContrast({"brightnessValue": 0, "contrastValue": bad_contrast}).compute(img)
    np.testing.assert_array_equal(result, img)


def test_brightness_contrast_float_string_matches_exporter():
    img = np.full((16, 16, 3), 100, dtype=np.uint8)
    params = {"brightnessValue": "10.5", "contrastValue": "1.5"}
    expected = BrightnessAndContrast(params).compute(img.copy())
    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="imageconversions_brightnessandcontrast", params=params)]
    )
    assert unsupported == []
    exported = _run_exported_pipeline(code, img.copy())
    np.testing.assert_array_equal(exported, expected)
