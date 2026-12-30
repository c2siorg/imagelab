import cv2
import numpy as np
import pytest

from app.operators.transformation.fft_spectrum import FftSpectrum
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestFftSpectrum:
    @pytest.fixture
    def pattern_bgr(self) -> np.ndarray:
        img = np.zeros((48, 48, 3), dtype=np.uint8)
        cv2.rectangle(img, (12, 12), (36, 36), (180, 140, 220), -1)
        return img

    @pytest.fixture
    def bgra_image(self, pattern_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((48, 48, 1), 195, dtype=np.uint8)
        return np.concatenate([pattern_bgr, alpha], axis=2)

    def test_spectrum_peak_at_center(self, pattern_bgr: np.ndarray):
        spec = FftSpectrum({"mode": "SPECTRUM", "log_scale": True}).compute(pattern_bgr)
        assert spec.shape == pattern_bgr.shape
        assert spec.dtype == np.uint8
        assert spec[24, 24, 0] == 255

    def test_low_pass_and_high_pass_filtering(self, pattern_bgr: np.ndarray):
        low = FftSpectrum({"mode": "LOW_PASS", "cutoff_radius": 10}).compute(pattern_bgr)
        high = FftSpectrum({"mode": "HIGH_PASS", "cutoff_radius": 10}).compute(pattern_bgr)
        assert low.shape == pattern_bgr.shape
        assert high.shape == pattern_bgr.shape
        # Low-pass keeps DC (small shift only from Gibbs ringing clipped at 0); high-pass strips DC
        assert abs(float(low.mean()) - float(pattern_bgr.mean())) < 5.0
        assert float(high.mean()) < float(pattern_bgr.mean()) / 2.0

        # Constant image: odd dimensions expose float truncation if np.rint is omitted
        const_img = np.full((77, 101), 200, dtype=np.uint8)
        const_low = FftSpectrum({"mode": "LOW_PASS", "cutoff_radius": 10}).compute(const_img)
        const_high = FftSpectrum({"mode": "HIGH_PASS", "cutoff_radius": 10}).compute(const_img)
        np.testing.assert_array_equal(const_low, const_img)
        np.testing.assert_array_equal(const_high, np.zeros_like(const_img))

        # Exporter must also preserve constant image exactly via np.rint
        code_low, _ = export_pipeline_to_python(
            [PipelineStep(type="transformation_fftspectrum", params={"mode": "LOW_PASS", "cutoff_radius": 10})]
        )
        code_high, _ = export_pipeline_to_python(
            [PipelineStep(type="transformation_fftspectrum", params={"mode": "HIGH_PASS", "cutoff_radius": 10})]
        )
        np.testing.assert_array_equal(_run_exported_pipeline(code_low, const_img.copy()), const_img)
        np.testing.assert_array_equal(_run_exported_pipeline(code_high, const_img.copy()), np.zeros_like(const_img))

    def test_1080p_filter_modes_fit_working_memory_budget(self):
        gray_1080p = np.full((1080, 1920), 128, dtype=np.uint8)
        bgr_1080p = np.full((1080, 1920, 3), 128, dtype=np.uint8)
        assert FftSpectrum({"mode": "LOW_PASS", "cutoff_radius": 20}).compute(gray_1080p).shape == gray_1080p.shape
        assert FftSpectrum({"mode": "HIGH_PASS", "cutoff_radius": 20}).compute(bgr_1080p).shape == bgr_1080p.shape

    def test_preserves_channel_layouts(self, pattern_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = cv2.cvtColor(pattern_bgr, cv2.COLOR_BGR2GRAY)
        gray_3d = gray_2d[:, :, np.newaxis]

        for mode in ("SPECTRUM", "LOW_PASS"):
            res_2d = FftSpectrum({"mode": mode}).compute(gray_2d)
            assert res_2d.shape == (48, 48)

            res_3d = FftSpectrum({"mode": mode}).compute(gray_3d)
            assert res_3d.shape == (48, 48, 1)
            np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

            res_bgra = FftSpectrum({"mode": mode}).compute(bgra_image)
            assert res_bgra.shape == (48, 48, 4)
            np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            FftSpectrum({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            FftSpectrum({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("mode", ["SPECTRUM", "LOW_PASS", "HIGH_PASS"])
    def test_exporter_parity(self, pattern_bgr: np.ndarray, bgra_image: np.ndarray, mode: str):
        params = {"mode": mode, "cutoff_radius": 12, "log_scale": True}
        code, warnings = export_pipeline_to_python([PipelineStep(type="transformation_fftspectrum", params=params)])
        assert warnings == []
        assert "np.fft.fft2" in code

        for img in (pattern_bgr, bgra_image, pattern_bgr[:, :, :1]):
            expected = FftSpectrum(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_cutoff(self, pattern_bgr: np.ndarray):
        params = {"mode": "LOW_PASS", "cutoff_radius": "20.0", "log_scale": False}
        code, warnings = export_pipeline_to_python([PipelineStep(type="transformation_fftspectrum", params=params)])
        assert warnings == []

        expected = FftSpectrum(params).compute(pattern_bgr)
        actual = _run_exported_pipeline(code, pattern_bgr.copy())
        np.testing.assert_array_equal(actual, expected)

    def test_working_memory_budget_guard(self, pattern_bgr: np.ndarray, monkeypatch: pytest.MonkeyPatch):
        from app.exceptions import MemoryLimitExceededException

        monkeypatch.setattr("app.operators.transformation.fft_spectrum.MAX_WORKING_MEMORY_BYTES", 1024)
        with pytest.raises(MemoryLimitExceededException, match="FFT working memory"):
            FftSpectrum({"mode": "SPECTRUM"}).compute(pattern_bgr)
