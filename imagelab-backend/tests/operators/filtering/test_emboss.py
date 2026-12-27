import numpy as np
import pytest

from app.operators.filtering.emboss import EmbossFilter
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestEmbossFilter:
    @pytest.fixture
    def gradient_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, 16:, :] = 200
        return img

    @pytest.fixture
    def bgra_image(self, gradient_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 180, dtype=np.uint8)
        return np.concatenate([gradient_bgr, alpha], axis=2)

    @pytest.fixture
    def gray_2d(self, gradient_bgr: np.ndarray) -> np.ndarray:
        return gradient_bgr[:, :, 0].copy()

    @pytest.fixture
    def gray_3d(self, gray_2d: np.ndarray) -> np.ndarray:
        return gray_2d[:, :, np.newaxis]

    def test_flat_region_shifts_to_bias(self):
        flat = np.full((16, 16, 3), 50, dtype=np.uint8)
        res = EmbossFilter({"direction": "SE", "strength": 1.0, "bias": 128, "grayscale": False}).compute(flat)
        assert res.shape == flat.shape
        assert res.dtype == np.uint8
        # Kernel sums to 1: 50 * 1 + 128 = 178
        assert np.all(res == 178)

    @pytest.mark.parametrize("direction", ["N", "NE", "E", "SE", "S", "SW", "W", "NW"])
    def test_all_compass_directions(self, gradient_bgr: np.ndarray, direction: str):
        res = EmbossFilter({"direction": direction, "strength": 1.5, "bias": 128}).compute(gradient_bgr)
        assert res.shape == gradient_bgr.shape
        assert res.dtype == np.uint8

    def test_grayscale_option_on_bgr_and_bgra(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray):
        res_bgr = EmbossFilter({"grayscale": True}).compute(gradient_bgr)
        assert res_bgr.shape == (32, 32)
        assert res_bgr.dtype == np.uint8

        res_bgra = EmbossFilter({"grayscale": True}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])
        np.testing.assert_array_equal(res_bgra[:, :, 0], res_bgra[:, :, 1])

    def test_preserves_2d_and_3d_single_channel_and_bgra_alpha(
        self, gray_2d: np.ndarray, gray_3d: np.ndarray, bgra_image: np.ndarray
    ):
        res_2d = EmbossFilter({"direction": "NW"}).compute(gray_2d)
        assert res_2d.shape == (32, 32)

        res_3d = EmbossFilter({"direction": "NW"}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = EmbossFilter({"direction": "E", "grayscale": False}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            EmbossFilter({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            EmbossFilter({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("grayscale", [False, True])
    def test_exporter_parity_across_layouts(
        self, gradient_bgr: np.ndarray, bgra_image: np.ndarray, gray_3d: np.ndarray, grayscale: bool
    ):
        params = {"direction": "NE", "strength": 1.5, "bias": 100, "grayscale": grayscale}
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_emboss", params=params)])
        assert warnings == []
        assert "cv2.filter2D" in code

        for img in (gradient_bgr, bgra_image, gray_3d):
            expected = EmbossFilter(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_non_finite_and_bool_params_fall_back_to_defaults(self, gradient_bgr: np.ndarray):
        expected = EmbossFilter({}).compute(gradient_bgr)
        actual = EmbossFilter({"strength": True, "bias": float("nan"), "grayscale": "FALSE"}).compute(gradient_bgr)
        np.testing.assert_array_equal(actual, expected)
