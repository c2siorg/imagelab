import cv2
import numpy as np
import pytest

from app.operators.segmentation.grabcut import GrabCutSegmentation
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestGrabCutSegmentation:
    @pytest.fixture
    def subject_bgr(self) -> np.ndarray:
        # Distinct bright textured object in the center over a dark uniform background
        img = np.full((64, 64, 3), 20, dtype=np.uint8)
        cv2.rectangle(img, (18, 18), (46, 46), (220, 180, 140), -1)
        cv2.circle(img, (32, 32), 8, (40, 230, 60), -1)
        return img

    @pytest.fixture
    def bgra_image(self, subject_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((64, 64, 1), 215, dtype=np.uint8)
        return np.concatenate([subject_bgr, alpha], axis=2)

    def test_foreground_extraction_zeros_outer_background(self, subject_bgr: np.ndarray):
        res = GrabCutSegmentation({"margin_percent": 15, "iterations": 3, "output_mode": "FOREGROUND"}).compute(
            subject_bgr
        )
        assert res.shape == subject_bgr.shape
        assert res.dtype == np.uint8
        assert np.all(res[0, 0] == 0)
        assert np.any(res[32, 32] > 0)

    def test_mask_and_overlay_modes(self, subject_bgr: np.ndarray):
        mask = GrabCutSegmentation({"margin_percent": 15, "iterations": 2, "output_mode": "MASK"}).compute(subject_bgr)
        assert mask.shape == subject_bgr.shape
        assert set(np.unique(mask)).issubset({0, 255})

        overlay = GrabCutSegmentation(
            {"margin_percent": 15, "iterations": 2, "output_mode": "OVERLAY", "overlay_color": "#ff0000"}
        ).compute(subject_bgr)
        assert overlay.shape == subject_bgr.shape
        assert not np.array_equal(overlay, subject_bgr)

    def test_preserves_channel_layouts(self, subject_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = cv2.cvtColor(subject_bgr, cv2.COLOR_BGR2GRAY)
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = GrabCutSegmentation({"output_mode": "MASK", "iterations": 2}).compute(gray_2d)
        assert res_2d.shape == (64, 64)

        res_3d = GrabCutSegmentation({"output_mode": "MASK", "iterations": 2}).compute(gray_3d)
        assert res_3d.shape == (64, 64, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = GrabCutSegmentation({"output_mode": "FOREGROUND", "iterations": 2}).compute(bgra_image)
        assert res_bgra.shape == (64, 64, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            GrabCutSegmentation({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            GrabCutSegmentation({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

        with pytest.raises(ValueError, match="at least 8x8"):
            GrabCutSegmentation({}).compute(np.zeros((4, 4, 3), dtype=np.uint8))

    @pytest.mark.parametrize("output_mode", ["FOREGROUND", "MASK", "OVERLAY"])
    def test_exporter_parity(self, subject_bgr: np.ndarray, bgra_image: np.ndarray, output_mode: str):
        params = {"margin_percent": 15, "iterations": 2, "output_mode": output_mode, "overlay_color": "#00ff00"}
        code, warnings = export_pipeline_to_python([PipelineStep(type="segmentation_grabcut", params=params)])
        assert warnings == []
        assert "cv2.grabCut" in code

        for img in (subject_bgr, bgra_image):
            expected = GrabCutSegmentation(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    @staticmethod
    def _ambiguous_image() -> np.ndarray:
        # A soft object on a blurred, noisy background, where GrabCut's result depends on its random start
        img = cv2.GaussianBlur(np.random.default_rng(0).integers(0, 256, (64, 64, 3), dtype=np.uint8), (9, 9), 0)
        cv2.circle(img, (32, 32), 16, (60, 160, 90), -1)
        return cv2.GaussianBlur(img, (5, 5), 0)

    def test_same_result_whatever_the_rng_state(self):
        image = self._ambiguous_image()
        results = []
        for seed in range(5):
            cv2.setRNGSeed(seed)  # e.g. the state left behind by an earlier K-Means block
            results.append(GrabCutSegmentation({"output_mode": "MASK"}).compute(image.copy()))
        for result in results[1:]:
            np.testing.assert_array_equal(result, results[0])

    def test_exported_script_matches_whatever_the_rng_state(self):
        image = self._ambiguous_image()
        params = {"output_mode": "MASK"}
        code, _ = export_pipeline_to_python([PipelineStep(type="segmentation_grabcut", params=params)])
        assert "cv2.setRNGSeed(0)" in code

        cv2.setRNGSeed(3)
        expected = GrabCutSegmentation(params).compute(image.copy())
        cv2.setRNGSeed(11)
        np.testing.assert_array_equal(_run_exported_pipeline(code, image.copy()), expected)
