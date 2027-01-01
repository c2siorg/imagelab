import cv2
import numpy as np
import pytest

from app.operators.filtering.custom_kernel import CustomKernel
from app.operators.registry import OPERATOR_REGISTRY, get_operator
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestCustomKernel:
    @pytest.fixture
    def gradient_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, 16:, :] = 200
        return img

    @pytest.fixture
    def bgra_image(self, gradient_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 175, dtype=np.uint8)
        return np.concatenate([gradient_bgr, alpha], axis=2)

    @pytest.fixture
    def gray_2d(self, gradient_bgr: np.ndarray) -> np.ndarray:
        return gradient_bgr[:, :, 0].copy()

    @pytest.fixture
    def gray_3d(self, gray_2d: np.ndarray) -> np.ndarray:
        return gray_2d[:, :, np.newaxis]

    def test_registry_lookup(self):
        assert "filtering_customkernel" in OPERATOR_REGISTRY
        assert get_operator("filtering_customkernel") is CustomKernel

    @pytest.mark.parametrize("preset", ["SHARPEN", "EDGE", "EMBOSS", "BOX"])
    @pytest.mark.parametrize("size", [3, 5, "3", "5"])
    def test_presets_3x3_and_5x5(self, gradient_bgr: np.ndarray, preset: str, size: int | str):
        res = CustomKernel({"preset": preset, "size": size}).compute(gradient_bgr)
        assert res.shape == gradient_bgr.shape
        assert res.dtype == np.uint8

    def test_box_preset_averages_pixels(self):
        img = np.zeros((16, 16, 3), dtype=np.uint8)
        img[:, :8, :] = 90
        img[:, 8:, :] = 180
        res = CustomKernel({"preset": "BOX", "size": 3}).compute(img)
        assert np.all(res[:, 1:6, :] == 90)
        assert np.all(res[:, 10:15, :] == 180)
        assert np.all((res[:, 7, :] > 90) & (res[:, 7, :] < 180))

    def test_custom_string_and_list_kernels(self, gradient_bgr: np.ndarray):
        kernel_str = "0, -1, 0; -1, 5, -1; 0, -1, 0"
        kernel_list = [[0, -1, 0], [-1, 5, -1], [0, -1, 0]]
        kernel_json = "[[0, -1, 0], [-1, 5, -1], [0, -1, 0]]"

        res_str = CustomKernel({"preset": "CUSTOM", "kernel": kernel_str}).compute(gradient_bgr)
        res_list = CustomKernel({"preset": "CUSTOM", "kernel": kernel_list}).compute(gradient_bgr)
        res_json = CustomKernel({"preset": "CUSTOM", "kernel": kernel_json}).compute(gradient_bgr)

        np.testing.assert_array_equal(res_str, res_list)
        np.testing.assert_array_equal(res_str, res_json)

    def test_custom_5x5_kernel(self, gradient_bgr: np.ndarray):
        kernel_5x5 = "0 0 0 0 0\n0 0 0 0 0\n0 0 1 0 0\n0 0 0 0 0\n0 0 0 0 0"
        res = CustomKernel({"preset": "CUSTOM", "size": "5", "kernel": kernel_5x5}).compute(gradient_bgr)
        np.testing.assert_array_equal(res, gradient_bgr)

    def test_normalize_divides_non_zero_sum_and_ignores_zero_sum(self):
        flat = np.full((16, 16, 3), 40, dtype=np.uint8)
        # Sum is 18 -> normalized becomes average blur (keeps value 40)
        norm_res = CustomKernel(
            {
                "preset": "CUSTOM",
                "kernel": [[2, 2, 2], [2, 2, 2], [2, 2, 2]],
                "normalize": True,
            }
        ).compute(flat)
        assert np.all(norm_res == 40)

        raw_res = CustomKernel(
            {
                "preset": "CUSTOM",
                "kernel": [[2, 2, 2], [2, 2, 2], [2, 2, 2]],
                "normalize": False,
            }
        ).compute(flat)
        assert np.all(raw_res == 255)

        # Zero-sum kernel with normalize=True must not divide by zero or produce NaNs
        edge_norm = CustomKernel({"preset": "EDGE", "normalize": True}).compute(flat)
        assert np.all(edge_norm == 0)

    def test_preserves_2d_3d_single_channel_and_bgra_alpha(
        self, gray_2d: np.ndarray, gray_3d: np.ndarray, bgra_image: np.ndarray
    ):
        params = {"preset": "SHARPEN", "size": 3}

        res_2d = CustomKernel(params).compute(gray_2d)
        assert res_2d.shape == (32, 32)
        assert res_2d.dtype == np.uint8

        res_3d = CustomKernel(params).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = CustomKernel(params).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])
        sharpen_k = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32)
        expected_bgr = cv2.filter2D(bgra_image[:, :, :3], cv2.CV_32F, sharpen_k)
        np.testing.assert_array_equal(res_bgra[:, :, :3], np.clip(expected_bgr, 0, 255).astype(np.uint8))

    def test_invalid_inputs_raise(self, gradient_bgr: np.ndarray):
        with pytest.raises(ValueError, match="invalid or empty"):
            CustomKernel({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            CustomKernel({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

        with pytest.raises(ValueError, match="preset"):
            CustomKernel({"preset": "INVALID"}).compute(gradient_bgr)

        with pytest.raises(ValueError, match="size"):
            CustomKernel({"preset": "SHARPEN", "size": 4}).compute(gradient_bgr)

        for bad_kernel in [
            "",
            "1, 2; 3, 4",
            "1, 2, 3, 4; 1, 2, 3, 4; 1, 2, 3, 4; 1, 2, 3, 4",
            "1, 2, 3; 4, 5; 7, 8, 9",
            "0, nan, 0; 0, 1, 0; 0, 0, 0",
            "0, inf, 0; 0, 1, 0; 0, 0, 0",
            "0, abc, 0; 0, 1, 0; 0, 0, 0",
            [[True, 0, 0], [0, 1, 0], [0, 0, 0]],
            [[0, float("nan"), 0], [0, 1, 0], [0, 0, 0]],
        ]:
            with pytest.raises(ValueError):
                CustomKernel({"preset": "CUSTOM", "kernel": bad_kernel}).compute(gradient_bgr)

    @pytest.mark.parametrize(
        "params",
        [
            {"preset": "CUSTOM", "kernel": "0, -1, 0; -1, 5, -1; 0, -1, 0", "normalize": False},
            {"preset": "BOX", "size": 5, "normalize": True},
            {"preset": "EDGE", "size": 3, "normalize": True},
            {"preset": "EMBOSS", "size": 5, "normalize": False},
        ],
    )
    def test_exporter_parity_across_layouts(
        self,
        gradient_bgr: np.ndarray,
        bgra_image: np.ndarray,
        gray_2d: np.ndarray,
        gray_3d: np.ndarray,
        params: dict,
    ):
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_customkernel", params=params)])
        assert warnings == []
        assert "cv2.filter2D" in code

        for img in (gradient_bgr, bgra_image, gray_2d, gray_3d):
            expected = CustomKernel(params).compute(img.copy())
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)
