import cv2
import numpy as np
import pytest

from app.operators.geometric.shear_image import ShearImage
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestShearImage:
    @pytest.fixture
    def box_bgr(self) -> np.ndarray:
        img = np.zeros((48, 48, 3), dtype=np.uint8)
        cv2.rectangle(img, (16, 12), (32, 36), (100, 200, 250), -1)
        return img

    @pytest.fixture
    def bgra_image(self, box_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((48, 48, 1), 220, dtype=np.uint8)
        return np.concatenate([box_bgr, alpha], axis=2)

    def test_zero_shear_is_identity(self, box_bgr: np.ndarray):
        res = ShearImage({"shear_x": 0.0, "shear_y": 0.0}).compute(box_bgr)
        assert res.shape == box_bgr.shape
        np.testing.assert_array_equal(res, box_bgr)

    def test_shear_x_and_y_warp_image(self, box_bgr: np.ndarray):
        res = ShearImage({"shear_x": 0.3, "shear_y": -0.2, "border_mode": "REPLICATE"}).compute(box_bgr)
        assert res.shape == box_bgr.shape
        assert not np.array_equal(res, box_bgr)

    @pytest.mark.parametrize("sx,sy", [(1.0, 1.0), (-1.0, -1.0)])
    def test_same_sign_endpoints_remain_invertible_and_preserve_center(self, sx: float, sy: float):
        ramp = np.arange(25, dtype=np.uint8).reshape(5, 5)
        res = ShearImage({"shear_x": sx, "shear_y": sy, "border_mode": "CONSTANT"}).compute(ramp)
        assert res.shape == (5, 5)
        assert res[2, 2] == ramp[2, 2]
        assert len(np.unique(res)) > 3

        code, warnings = export_pipeline_to_python(
            [PipelineStep(type="geometric_shear", params={"shear_x": sx, "shear_y": sy, "border_mode": "CONSTANT"})]
        )
        assert warnings == []
        np.testing.assert_array_equal(_run_exported_pipeline(code, ramp.copy()), res)

    def test_preserves_channel_layouts(self, box_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = cv2.cvtColor(box_bgr, cv2.COLOR_BGR2GRAY)
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = ShearImage({"shear_x": 0.25}).compute(gray_2d)
        assert res_2d.shape == (48, 48)

        res_3d = ShearImage({"shear_x": 0.25}).compute(gray_3d)
        assert res_3d.shape == (48, 48, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = ShearImage({"shear_x": 0.25}).compute(bgra_image)
        assert res_bgra.shape == (48, 48, 4)

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            ShearImage({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            ShearImage({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("border_mode", ["CONSTANT", "REPLICATE", "REFLECT_101"])
    def test_exporter_parity(self, box_bgr: np.ndarray, bgra_image: np.ndarray, border_mode: str):
        params = {"shear_x": 0.25, "shear_y": -0.1, "border_mode": border_mode}
        code, warnings = export_pipeline_to_python([PipelineStep(type="geometric_shear", params=params)])
        assert warnings == []
        assert "cv2.warpAffine" in code

        for img in (box_bgr, bgra_image, box_bgr[:, :, :1]):
            expected = ShearImage(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)
