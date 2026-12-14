import numpy as np
import pytest

from app.operators.filtering.difference_of_gaussians import DifferenceOfGaussians
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestDifferenceOfGaussians:
    @pytest.fixture
    def step_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, 16:, :] = 220
        return img

    @pytest.fixture
    def bgra_image(self, step_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 175, dtype=np.uint8)
        return np.concatenate([step_bgr, alpha], axis=2)

    def test_highlights_edge_in_grayscale_mode(self, step_bgr: np.ndarray):
        res = DifferenceOfGaussians({"sigma_low": 0.8, "sigma_high": 2.4, "normalize": True}).compute(step_bgr)
        assert res.shape == (32, 32)
        assert res.dtype == np.uint8
        assert res[:, 14:18].max() == 255
        assert res[:, 0].max() == 0

    def test_preserves_channel_layouts(self, step_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_3d = step_bgr[:, :, :1]
        res_3d = DifferenceOfGaussians({"output_mode": "GRAYSCALE"}).compute(gray_3d)
        assert res_3d.shape == (32, 32, 1)

        res_preserve = DifferenceOfGaussians({"output_mode": "PRESERVE_CHANNELS"}).compute(step_bgr)
        assert res_preserve.shape == step_bgr.shape

        res_bgra = DifferenceOfGaussians({"output_mode": "GRAYSCALE"}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        np.testing.assert_array_equal(res_bgra[:, :, 3], bgra_image[:, :, 3])

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            DifferenceOfGaussians({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            DifferenceOfGaussians({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    def test_working_memory_budget_guard(self, step_bgr: np.ndarray, monkeypatch: pytest.MonkeyPatch):
        from app.exceptions import MemoryLimitExceededException
        from app.operators.filtering import difference_of_gaussians as mod

        monkeypatch.setattr(mod, "MAX_IMAGE_MEMORY_BYTES", 1024)
        with pytest.raises(MemoryLimitExceededException):
            DifferenceOfGaussians({}).compute(step_bgr)

    @pytest.mark.parametrize(
        "output_mode,normalize",
        [("GRAYSCALE", True), ("PRESERVE_CHANNELS", False)],
    )
    def test_exporter_parity(self, step_bgr: np.ndarray, bgra_image: np.ndarray, output_mode: str, normalize: bool):
        params = {
            "sigma_low": 1.0,
            "sigma_high": 2.5,
            "ksize": 5,
            "normalize": normalize,
            "output_mode": output_mode,
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_dog", params=params)])
        assert warnings == []
        assert "cv2.GaussianBlur" in code

        for img in (step_bgr, bgra_image, step_bgr[:, :, :1]):
            expected = DifferenceOfGaussians(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, step_bgr: np.ndarray):
        params = {
            "sigma_low": "1.2",
            "sigma_high": "Infinity",
            "ksize": "4.0",
            "normalize": "false",
            "output_mode": "PRESERVE_CHANNELS",
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="filtering_dog", params=params)])
        assert warnings == []
        expected = DifferenceOfGaussians(params).compute(step_bgr)
        actual = _run_exported_pipeline(code, step_bgr.copy())
        np.testing.assert_array_equal(actual, expected)

    def test_graph_validator_dog_output_channels(self):
        from app.models.graph import PipelineGraph
        from app.services.graph_engine import GraphTypeError, compile_graph

        # BGR -> DoG(GRAYSCALE) -> Otsu (expects 1ch) succeeds
        gray_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "dog", "type": "filtering_dog", "params": {"output_mode": "GRAYSCALE"}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "dog"},
                    {"from": "dog", "to": "otsu"},
                ],
            }
        )
        steps = compile_graph(gray_graph, input_channels=3)
        assert [s.type for s in steps] == [
            "basic_readimage",
            "filtering_dog",
            "thresholding_otsuthreshold",
        ]

        # BGR -> DoG(PRESERVE_CHANNELS) -> Otsu fails (outputs 3ch)
        preserve_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "dog", "type": "filtering_dog", "params": {"output_mode": "PRESERVE_CHANNELS"}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "dog"},
                    {"from": "dog", "to": "otsu"},
                ],
            }
        )
        with pytest.raises(GraphTypeError):
            compile_graph(preserve_graph, input_channels=3)
