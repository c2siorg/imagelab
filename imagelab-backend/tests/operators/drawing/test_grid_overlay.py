import numpy as np
import pytest

from app.operators.drawing.grid_overlay import GridOverlay
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestGridOverlay:
    @pytest.fixture
    def dark_bgr(self) -> np.ndarray:
        return np.zeros((60, 60, 3), dtype=np.uint8)

    @pytest.fixture
    def bgra_image(self, dark_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((60, 60, 1), 185, dtype=np.uint8)
        return np.concatenate([dark_bgr, alpha], axis=2)

    def test_draws_grid_and_crosshair(self, dark_bgr: np.ndarray):
        res = GridOverlay(
            {"rows": 3, "cols": 3, "show_crosshair": True, "color": "#00ff00", "thickness": 1, "opacity": 1.0}
        ).compute(dark_bgr)
        assert res.shape == dark_bgr.shape
        assert res.dtype == np.uint8
        # Line at y=20 and center crosshair at (30, 30)
        assert res[20, 10, 1] == 255
        assert res[30, 30, 1] == 255

    def test_promotes_grayscale_and_preserves_bgra_alpha(self, bgra_image: np.ndarray):
        gray_2d = np.zeros((60, 60), dtype=np.uint8)
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = GridOverlay({"rows": 2, "cols": 2}).compute(gray_2d)
        assert res_2d.shape == (60, 60, 3)

        res_3d = GridOverlay({"rows": 2, "cols": 2}).compute(gray_3d)
        assert res_3d.shape == (60, 60, 3)
        np.testing.assert_array_equal(res_3d, res_2d)

        res_bgra = GridOverlay({"rows": 2, "cols": 2}).compute(bgra_image)
        assert res_bgra.shape == (60, 60, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            GridOverlay({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            GridOverlay({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("show_crosshair", [False, True])
    def test_exporter_parity(self, dark_bgr: np.ndarray, bgra_image: np.ndarray, show_crosshair: bool):
        params = {
            "rows": 3,
            "cols": 4,
            "show_crosshair": show_crosshair,
            "color": "#ff0000",
            "thickness": 1,
            "opacity": 0.8,
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="drawingoperations_gridoverlay", params=params)])
        assert warnings == []
        assert "cv2.line" in code

        for img in (dark_bgr, bgra_image, dark_bgr[:, :, :1]):
            expected = GridOverlay(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, dark_bgr: np.ndarray):
        params = {
            "rows": "5.0",
            "cols": "4.0",
            "show_crosshair": "true",
            "color": "#0000ff",
            "thickness": "2.0",
            "opacity": "Infinity",
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="drawingoperations_gridoverlay", params=params)])
        assert warnings == []
        expected = GridOverlay(params).compute(dark_bgr)
        actual = _run_exported_pipeline(code, dark_bgr.copy())
        np.testing.assert_array_equal(actual, expected)

    def test_graph_validator_promotes_gray_to_bgr(self):
        from app.models.graph import PipelineGraph
        from app.services.graph_engine import GraphTypeError, compile_graph

        # Grayscale (1ch) -> Grid Overlay (promotes to 3ch) -> Adaptive Threshold (expects 1ch) should fail
        invalid_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "grid", "type": "drawingoperations_gridoverlay", "params": {"rows": 3, "cols": 3}},
                    {"id": "adapt", "type": "thresholding_adaptivethreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "grid"},
                    {"from": "grid", "to": "adapt"},
                ],
            }
        )
        with pytest.raises(GraphTypeError):
            compile_graph(invalid_graph, input_channels=1)

        # Grayscale (1ch) -> Grid Overlay (3ch) -> Canny (accepts 3ch) succeeds
        valid_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "grid", "type": "drawingoperations_gridoverlay", "params": {"rows": 3, "cols": 3}},
                    {"id": "canny", "type": "edgedetection_canny", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "grid"},
                    {"from": "grid", "to": "canny"},
                ],
            }
        )
        steps = compile_graph(valid_graph, input_channels=1)
        assert [s.type for s in steps] == [
            "basic_readimage",
            "drawingoperations_gridoverlay",
            "edgedetection_canny",
        ]
