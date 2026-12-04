import numpy as np
import pytest

from app.operators.conversions.white_balance import WhiteBalance
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestWhiteBalance:
    @pytest.fixture
    def warm_cast_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, :, 0] = 60  # B
        img[:, :, 1] = 120  # G
        img[:, :, 2] = 200  # R
        return img

    @pytest.fixture
    def bgra_image(self, warm_cast_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 190, dtype=np.uint8)
        return np.concatenate([warm_cast_bgr, alpha], axis=2)

    def test_gray_world_equalizes_channel_means(self, warm_cast_bgr: np.ndarray):
        res = WhiteBalance({"mode": "GRAY_WORLD"}).compute(warm_cast_bgr)
        assert res.shape == warm_cast_bgr.shape
        assert res.dtype == np.uint8
        means = res.mean(axis=(0, 1))
        assert abs(means[0] - means[1]) < 3.0
        assert abs(means[1] - means[2]) < 3.0

    def test_white_patch_boosts_highlights(self, warm_cast_bgr: np.ndarray):
        res = WhiteBalance({"mode": "WHITE_PATCH"}).compute(warm_cast_bgr)
        assert res.shape == warm_cast_bgr.shape
        assert res.max() == 255

    def test_manual_temperature_and_tint(self, warm_cast_bgr: np.ndarray):
        cooler = WhiteBalance({"mode": "MANUAL", "temperature": -50, "tint": 0}).compute(warm_cast_bgr)
        assert cooler[:, :, 0].mean() > warm_cast_bgr[:, :, 0].mean()
        assert cooler[:, :, 2].mean() < warm_cast_bgr[:, :, 2].mean()

        greener = WhiteBalance({"mode": "MANUAL", "temperature": 0, "tint": 50}).compute(warm_cast_bgr)
        assert greener[:, :, 1].mean() > warm_cast_bgr[:, :, 1].mean()

    def test_grayscale_passthrough_and_bgra_alpha_preservation(self, bgra_image: np.ndarray):
        gray_2d = np.full((24, 24), 100, dtype=np.uint8)
        np.testing.assert_array_equal(WhiteBalance({"mode": "GRAY_WORLD"}).compute(gray_2d), gray_2d)

        gray_3d = gray_2d[:, :, np.newaxis]
        res_3d = WhiteBalance({"mode": "GRAY_WORLD"}).compute(gray_3d)
        assert res_3d.shape == (24, 24, 1)
        np.testing.assert_array_equal(res_3d, gray_3d)

        res_bgra = WhiteBalance({"mode": "GRAY_WORLD"}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            WhiteBalance({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            WhiteBalance({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("mode", ["GRAY_WORLD", "WHITE_PATCH", "MANUAL"])
    def test_exporter_parity(self, warm_cast_bgr: np.ndarray, bgra_image: np.ndarray, mode: str):
        params = {"mode": mode, "temperature": 30, "tint": -20}
        code, warnings = export_pipeline_to_python([PipelineStep(type="imageconversions_whitebalance", params=params)])
        assert warnings == []

        for img in (warm_cast_bgr, bgra_image):
            expected = WhiteBalance(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)
