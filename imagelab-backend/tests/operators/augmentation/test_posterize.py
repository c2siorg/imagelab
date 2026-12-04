import numpy as np
import pytest

from app.operators.augmentation.posterize import PosterizeSolarize
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestPosterizeSolarize:
    @pytest.fixture
    def ramp_bgr(self) -> np.ndarray:
        vals = np.linspace(0, 255, 64, dtype=np.uint8)
        row = np.repeat(vals[:, np.newaxis], 3, axis=1)
        return np.tile(row[np.newaxis, :, :], (16, 1, 1))

    @pytest.fixture
    def bgra_image(self, ramp_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((16, 64, 1), 175, dtype=np.uint8)
        return np.concatenate([ramp_bgr, alpha], axis=2)

    def test_posterize_reduces_unique_levels(self, ramp_bgr: np.ndarray):
        res = PosterizeSolarize({"mode": "POSTERIZE", "bits": 2}).compute(ramp_bgr)
        assert res.shape == ramp_bgr.shape
        assert res.dtype == np.uint8
        assert len(np.unique(res)) <= 4

    def test_solarize_inverts_above_threshold(self):
        img = np.array([[50, 128, 200]], dtype=np.uint8)
        res = PosterizeSolarize({"mode": "SOLARIZE", "threshold": 128}).compute(img)
        np.testing.assert_array_equal(res, np.array([[50, 127, 55]], dtype=np.uint8))

    def test_both_mode_and_channel_preservation(self, bgra_image: np.ndarray):
        gray_2d = bgra_image[:, :, 0]
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = PosterizeSolarize({"mode": "BOTH", "bits": 3, "threshold": 120}).compute(gray_2d)
        assert res_2d.shape == (16, 64)

        res_3d = PosterizeSolarize({"mode": "BOTH", "bits": 3, "threshold": 120}).compute(gray_3d)
        assert res_3d.shape == (16, 64, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = PosterizeSolarize({"mode": "BOTH", "bits": 3, "threshold": 120}).compute(bgra_image)
        assert res_bgra.shape == (16, 64, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            PosterizeSolarize({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            PosterizeSolarize({}).compute(np.zeros((8, 8, 2), dtype=np.uint8))

    @pytest.mark.parametrize("mode", ["POSTERIZE", "SOLARIZE", "BOTH"])
    def test_exporter_parity(self, ramp_bgr: np.ndarray, bgra_image: np.ndarray, mode: str):
        params = {"mode": mode, "bits": 3, "threshold": 128}
        code, warnings = export_pipeline_to_python([PipelineStep(type="augmentation_posterize", params=params)])
        assert warnings == []

        for img in (ramp_bgr, bgra_image, ramp_bgr[:, :, :1]):
            expected = PosterizeSolarize(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, ramp_bgr: np.ndarray):
        params = {"mode": "BOTH", "bits": "3.0", "threshold": "Infinity"}
        code, warnings = export_pipeline_to_python([PipelineStep(type="augmentation_posterize", params=params)])
        assert warnings == []

        expected = PosterizeSolarize(params).compute(ramp_bgr)
        actual = _run_exported_pipeline(code, ramp_bgr.copy())
        np.testing.assert_array_equal(actual, expected)
