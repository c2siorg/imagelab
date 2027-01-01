import cv2
import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.filtering.sharpen import Sharpen
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


@pytest.mark.parametrize("bad_strength", [float("nan"), float("inf"), float("-inf"), "nan", True])
def test_sharpen_non_finite_and_bool_strength_defaults_to_one(bad_strength):
    img = np.zeros((16, 16, 3), dtype=np.uint8)
    cv2.rectangle(img, (4, 4), (11, 11), (120, 180, 220), -1)

    expected = Sharpen({"strength": 1.0}).compute(img.copy())
    actual = Sharpen({"strength": bad_strength}).compute(img.copy())
    np.testing.assert_array_equal(actual, expected)

    code, unsupported = export_pipeline_to_python(
        [PipelineStep(type="filtering_sharpen", params={"strength": bad_strength})]
    )
    assert unsupported == []
    exported = _run_exported_pipeline(code, img.copy())
    np.testing.assert_array_equal(exported, actual)
