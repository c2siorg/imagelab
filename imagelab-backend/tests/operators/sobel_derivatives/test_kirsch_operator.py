import cv2
import numpy as np
import pytest

from app.operators.sobel_derivatives.kirsch_operator import KirschOperator
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestKirschOperator:
    @pytest.fixture
    def edge_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, 16:, :] = 200
        return img

    @pytest.fixture
    def bgra_image(self, edge_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 170, dtype=np.uint8)
        return np.concatenate([edge_bgr, alpha], axis=2)

    def test_all_max_highlights_edge(self, edge_bgr: np.ndarray):
        res = KirschOperator({"direction": "ALL_MAX", "normalize": True}).compute(edge_bgr)
        assert res.shape == (32, 32)
        assert res.dtype == np.uint8
        assert res[:, 15:17].max() == 255
        assert res[:, 0].max() == 0

    def test_preserves_channel_layouts(self, edge_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = cv2.cvtColor(edge_bgr, cv2.COLOR_BGR2GRAY)
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = KirschOperator({"direction": "E", "normalize": False}).compute(gray_2d)
        assert res_2d.shape == (32, 32)

        res_3d = KirschOperator({"direction": "E", "normalize": False}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = KirschOperator({"direction": "ALL_MAX", "normalize": True}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            KirschOperator({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            KirschOperator({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("direction,normalize", [("ALL_MAX", True), ("N", False)])
    def test_exporter_parity(self, edge_bgr: np.ndarray, bgra_image: np.ndarray, direction: str, normalize: bool):
        params = {"direction": direction, "normalize": normalize}
        code, warnings = export_pipeline_to_python([PipelineStep(type="sobelderivatives_kirsch", params=params)])
        assert warnings == []
        assert "cv2.filter2D" in code

        for img in (edge_bgr, bgra_image, edge_bgr[:, :, :1]):
            expected = KirschOperator(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)
