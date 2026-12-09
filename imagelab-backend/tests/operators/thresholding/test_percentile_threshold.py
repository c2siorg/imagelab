import numpy as np
import pytest

from app.operators.thresholding.percentile_threshold import PercentileThreshold
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestPercentileThreshold:
    @pytest.fixture
    def gradient_bgr(self) -> np.ndarray:
        row = np.linspace(0, 255, 40, dtype=np.uint8)
        gray = np.tile(row, (20, 1))
        return np.stack([gray, gray, gray], axis=2)

    @pytest.fixture
    def bgra_image(self, gradient_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((20, 40, 1), 150, dtype=np.uint8)
        return np.concatenate([gradient_bgr, alpha], axis=2)

    def test_percentile_splits_image_at_cutoff(self, gradient_bgr: np.ndarray):
        res = PercentileThreshold({"percentile": 75, "threshold_type": "BINARY", "max_value": 255}).compute(
            gradient_bgr
        )
        assert res.shape == (20, 40)
        assert set(np.unique(res)).issubset({0, 255})
        assert 0.2 <= (res > 0).mean() <= 0.35

    def test_preserves_channel_layouts(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = gradient_bgr[:, :, 0]
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = PercentileThreshold({"percentile": 50}).compute(gray_2d)
        assert res_2d.shape == (20, 40)

        res_3d = PercentileThreshold({"percentile": 50}).compute(gray_3d)
        assert res_3d.shape == (20, 40, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = PercentileThreshold({"percentile": 50}).compute(bgra_image)
        assert res_bgra.shape == (20, 40, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            PercentileThreshold({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            PercentileThreshold({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("thresh_type", ["BINARY", "BINARY_INV", "TOZERO"])
    def test_exporter_parity(self, gradient_bgr: np.ndarray, bgra_image: np.ndarray, thresh_type: str):
        params = {"percentile": 60, "threshold_type": thresh_type, "max_value": 200}
        code, warnings = export_pipeline_to_python([PipelineStep(type="thresholding_percentile", params=params)])
        assert warnings == []
        assert "np.percentile" in code

        for img in (gradient_bgr, bgra_image, gradient_bgr[:, :, :1]):
            expected = PercentileThreshold(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_params(self, gradient_bgr: np.ndarray):
        params = {"percentile": "60.0", "threshold_type": "BINARY", "max_value": "100.0"}
        code, warnings = export_pipeline_to_python([PipelineStep(type="thresholding_percentile", params=params)])
        assert warnings == []
        np.testing.assert_array_equal(
            _run_exported_pipeline(code, gradient_bgr.copy()),
            PercentileThreshold(params).compute(gradient_bgr),
        )

    def test_graph_validator_allows_bgr_to_percentile_to_otsu(self):
        from app.models.graph import PipelineGraph
        from app.services.graph_engine import compile_graph

        graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "pct", "type": "thresholding_percentile", "params": {"percentile": 50}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "pct"},
                    {"from": "pct", "to": "otsu"},
                ],
            }
        )
        steps = compile_graph(graph, input_channels=3)
        assert [s.type for s in steps] == [
            "basic_readimage",
            "thresholding_percentile",
            "thresholding_otsuthreshold",
        ]
