import numpy as np
import pytest

from app.operators.filtering.high_pass import HighPassFilter
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestHighPassFilter:
    @pytest.fixture
    def textured_bgr(self) -> np.ndarray:
        img = np.full((32, 32, 3), 80, dtype=np.uint8)
        img[8:24, 8:24, :] = 180
        return img

    @pytest.fixture
    def bgra_image(self, textured_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 205, dtype=np.uint8)
        return np.concatenate([textured_bgr, alpha], axis=2)

    def test_flat_image_outputs_bias_in_high_pass_mode(self):
        flat = np.full((24, 24, 3), 90, dtype=np.uint8)
        res = HighPassFilter({"mode": "HIGH_PASS", "kernel_size": 5, "bias": 128}).compute(flat)
        assert np.all(res == 128)

    def test_detail_boost_increases_edge_contrast(self, textured_bgr: np.ndarray):
        boosted = HighPassFilter({"mode": "DETAIL_BOOST", "kernel_size": 9, "strength": 1.5}).compute(textured_bgr)
        assert boosted.shape == textured_bgr.shape
        assert boosted.dtype == np.uint8
        assert boosted.max() > textured_bgr.max() or boosted.min() < textured_bgr.min()

    def test_even_kernel_is_rounded_to_odd_and_channels_preserved(
        self, textured_bgr: np.ndarray, bgra_image: np.ndarray
    ):
        gray_2d = textured_bgr[:, :, 0]
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = HighPassFilter({"kernel_size": 8}).compute(gray_2d)
        assert res_2d.shape == (32, 32)

        res_3d = HighPassFilter({"kernel_size": 8}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = HighPassFilter({"kernel_size": 8, "mode": "DETAIL_BOOST"}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            HighPassFilter({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            HighPassFilter({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("mode", ["HIGH_PASS", "DETAIL_BOOST"])
    def test_exporter_parity(self, textured_bgr: np.ndarray, bgra_image: np.ndarray, mode: str):
        params = {"mode": mode, "kernel_size": 9, "strength": 1.5, "bias": 128}
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_highpass", params=params)])
        assert warnings == []
        assert "cv2.GaussianBlur" in code

        for img in (textured_bgr, bgra_image, textured_bgr[:, :, :1]):
            expected = HighPassFilter(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, textured_bgr: np.ndarray):
        params = {"mode": "HIGH_PASS", "kernel_size": "5.0", "strength": "Infinity", "bias": "100.0"}
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_highpass", params=params)])
        assert warnings == []

        expected = HighPassFilter(params).compute(textured_bgr)
        actual = _run_exported_pipeline(code, textured_bgr.copy())
        np.testing.assert_array_equal(actual, expected)
