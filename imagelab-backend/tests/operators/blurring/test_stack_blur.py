import numpy as np
import pytest

from app.operators.blurring.stack_blur import StackBlur
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestStackBlur:
    @pytest.fixture
    def step_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[8:24, 8:24, :] = 220
        return img

    @pytest.fixture
    def bgra_image(self, step_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 160, dtype=np.uint8)
        return np.concatenate([step_bgr, alpha], axis=2)

    def test_smooths_sharp_edges(self, step_bgr: np.ndarray):
        res = StackBlur({"width": 7, "height": 7}).compute(step_bgr)
        assert res.shape == step_bgr.shape
        assert res.dtype == np.uint8
        assert not np.array_equal(res, step_bgr)
        assert 0 < res[8, 8, 0] < 220

    def test_preserves_channel_layouts_and_rounds_even_kernels(self, step_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = step_bgr[:, :, 0]
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = StackBlur({"width": 6, "height": 8}).compute(gray_2d)
        assert res_2d.shape == (32, 32)

        res_3d = StackBlur({"width": 6, "height": 8}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = StackBlur({"width": 5, "height": 5}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            StackBlur({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            StackBlur({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    def test_exporter_parity(self, step_bgr: np.ndarray, bgra_image: np.ndarray):
        params = {"width": 6, "height": 9}
        code, warnings = export_pipeline_to_python([PipelineStep(type="blurring_stackblur", params=params)])
        assert warnings == []
        assert "cv2.stackBlur" in code

        for img in (step_bgr, bgra_image, step_bgr[:, :, :1]):
            expected = StackBlur(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_params(self, step_bgr: np.ndarray):
        params = {"width": "10.0", "height": "Infinity"}
        code, warnings = export_pipeline_to_python([PipelineStep(type="blurring_stackblur", params=params)])
        assert warnings == []

        expected = StackBlur(params).compute(step_bgr)
        actual = _run_exported_pipeline(code, step_bgr.copy())
        np.testing.assert_array_equal(actual, expected)
