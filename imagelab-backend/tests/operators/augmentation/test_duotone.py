import numpy as np
import pytest

from app.operators.augmentation.duotone import DuotoneFilter
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestDuotoneFilter:
    @pytest.fixture
    def gradient_bgr(self) -> np.ndarray:
        row = np.linspace(0, 255, 32, dtype=np.uint8)
        gray = np.tile(row, (32, 1))
        return np.stack([gray, gray, gray], axis=2)

    @pytest.fixture
    def bgra_image(self, gradient_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 190, dtype=np.uint8)
        return np.concatenate([gradient_bgr, alpha], axis=2)

    def test_maps_dark_to_shadow_and_bright_to_highlight(self, gradient_bgr: np.ndarray):
        res = DuotoneFilter(
            {
                "shadow_color": "#000080",
                "highlight_color": "#ffff00",
                "strength": 1.0,
                "contrast": 1.0,
            }
        ).compute(gradient_bgr)
        assert res.shape == gradient_bgr.shape
        assert res.dtype == np.uint8
        # Leftmost column (lum=0) -> #000080 (BGR: 128, 0, 0)
        np.testing.assert_array_equal(res[0, 0], [128, 0, 0])
        # Rightmost column (lum=255) -> #ffff00 (BGR: 0, 255, 255)
        np.testing.assert_array_equal(res[0, -1], [0, 255, 255])

    def test_zero_strength_preserves_bgr_and_bgra(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray):
        res_bgr = DuotoneFilter({"strength": 0.0}).compute(gradient_bgr)
        np.testing.assert_array_equal(res_bgr, gradient_bgr)

        res_bgra = DuotoneFilter({"strength": 0.0}).compute(bgra_image)
        np.testing.assert_array_equal(res_bgra, bgra_image)

    def test_promotes_grayscale_and_preserves_bgra_alpha(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = gradient_bgr[:, :, 0]
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = DuotoneFilter({}).compute(gray_2d)
        assert res_2d.shape == (32, 32, 3)

        res_3d = DuotoneFilter({}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 3)
        np.testing.assert_array_equal(res_3d, res_2d)

        res_bgra = DuotoneFilter({}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            DuotoneFilter({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            DuotoneFilter({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("strength", [0.0, 0.75, 1.0])
    def test_exporter_parity(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray, strength: float):
        params = {
            "shadow_color": "#1a1a40",
            "highlight_color": "#ff9933",
            "strength": strength,
            "contrast": 1.2,
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="augmentation_duotone", params=params)])
        assert warnings == []

        for img in (gradient_bgr, bgra_image, gradient_bgr[:, :, :1]):
            expected = DuotoneFilter(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, gradient_bgr: np.ndarray):
        params = {
            "shadow_color": "#220044",
            "highlight_color": "#ffcc00",
            "strength": "0.8",
            "contrast": "Infinity",
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="augmentation_duotone", params=params)])
        assert warnings == []
        expected = DuotoneFilter(params).compute(gradient_bgr)
        actual = _run_exported_pipeline(code, gradient_bgr.copy())
        np.testing.assert_array_equal(actual, expected)

    def test_graph_validator_promotes_gray_to_bgr(self):
        from app.models.graph import PipelineGraph
        from app.services.graph_engine import GraphTypeError, compile_graph

        # Grayscale (1ch) -> Duotone (promotes to 3ch) -> Otsu (expects 1ch) should fail
        invalid_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "dt", "type": "augmentation_duotone", "params": {}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "dt"},
                    {"from": "dt", "to": "otsu"},
                ],
            }
        )
        with pytest.raises(GraphTypeError):
            compile_graph(invalid_graph, input_channels=1)

        # Grayscale (1ch) -> Duotone (3ch) -> Canny (accepts 3ch) succeeds
        valid_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "dt", "type": "augmentation_duotone", "params": {}},
                    {"id": "canny", "type": "edgedetection_canny", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "dt"},
                    {"from": "dt", "to": "canny"},
                ],
            }
        )
        steps = compile_graph(valid_graph, input_channels=1)
        assert [s.type for s in steps] == [
            "basic_readimage",
            "augmentation_duotone",
            "edgedetection_canny",
        ]
