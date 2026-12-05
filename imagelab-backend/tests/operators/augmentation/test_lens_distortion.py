import cv2
import numpy as np
import pytest

from app.operators.augmentation.lens_distortion import LensDistortion
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestLensDistortion:
    @pytest.fixture
    def grid_bgr(self) -> np.ndarray:
        img = np.full((64, 64, 3), 240, dtype=np.uint8)
        for p in range(8, 64, 16):
            cv2.line(img, (p, 0), (p, 63), (20, 40, 200), 1)
            cv2.line(img, (0, p), (63, p), (20, 40, 200), 1)
        return img

    @pytest.fixture
    def bgra_image(self, grid_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((64, 64, 1), 210, dtype=np.uint8)
        return np.concatenate([grid_bgr, alpha], axis=2)

    @pytest.fixture
    def gray_2d(self, grid_bgr: np.ndarray) -> np.ndarray:
        return cv2.cvtColor(grid_bgr, cv2.COLOR_BGR2GRAY)

    @pytest.fixture
    def gray_3d(self, gray_2d: np.ndarray) -> np.ndarray:
        return gray_2d[:, :, np.newaxis]

    def test_identity_when_zero_distortion_and_unit_zoom(self, grid_bgr: np.ndarray):
        res = LensDistortion({"k1": 0.0, "k2": 0.0, "zoom": 1.0}).compute(grid_bgr)
        assert res.shape == grid_bgr.shape
        np.testing.assert_array_equal(res, grid_bgr)

    def test_barrel_and_pincushion_modify_image(self, grid_bgr: np.ndarray):
        barrel = LensDistortion({"k1": 0.4, "k2": 0.1, "zoom": 1.0, "border_mode": "CONSTANT"}).compute(grid_bgr)
        pincushion = LensDistortion({"k1": -0.35, "k2": 0.0, "zoom": 1.0, "border_mode": "REFLECT_101"}).compute(
            grid_bgr
        )
        assert barrel.shape == grid_bgr.shape
        assert pincushion.shape == grid_bgr.shape
        assert not np.array_equal(barrel, grid_bgr)
        assert not np.array_equal(pincushion, grid_bgr)
        assert not np.array_equal(barrel, pincushion)

    def test_preserves_channel_layouts(self, gray_2d: np.ndarray, gray_3d: np.ndarray, bgra_image: np.ndarray):
        res_2d = LensDistortion({"k1": 0.25}).compute(gray_2d)
        assert res_2d.shape == (64, 64)

        res_3d = LensDistortion({"k1": 0.25}).compute(gray_3d)
        assert res_3d.shape == (64, 64, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = LensDistortion({"k1": 0.25, "border_mode": "REPLICATE"}).compute(bgra_image)
        assert res_bgra.shape == (64, 64, 4)

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            LensDistortion({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            LensDistortion({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("border_mode", ["CONSTANT", "REPLICATE", "REFLECT_101"])
    def test_exporter_parity_across_layouts(
        self, grid_bgr: np.ndarray, bgra_image: np.ndarray, gray_3d: np.ndarray, border_mode: str
    ):
        params = {"k1": 0.3, "k2": 0.05, "zoom": 1.1, "border_mode": border_mode}
        code, warnings = export_pipeline_to_python([PipelineStep(type="augmentation_lensdistortion", params=params)])
        assert warnings == []
        assert "cv2.remap" in code

        for img in (grid_bgr, bgra_image, gray_3d):
            expected = LensDistortion(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)
