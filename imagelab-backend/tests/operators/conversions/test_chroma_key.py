import numpy as np
import pytest

from app.operators.conversions.chroma_key import ChromaKey
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestChromaKey:
    @pytest.fixture
    def greenscreen_bgr(self) -> np.ndarray:
        img = np.zeros((32, 32, 3), dtype=np.uint8)
        img[:, :] = (0, 255, 0)  # Pure green backdrop
        img[10:22, 10:22] = (40, 60, 220)  # Reddish foreground subject
        return img

    @pytest.fixture
    def bgra_image(self, greenscreen_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((32, 32, 1), 240, dtype=np.uint8)
        return np.concatenate([greenscreen_bgr, alpha], axis=2)

    def test_bgra_transparent_keys_green_background(self, greenscreen_bgr: np.ndarray):
        res = ChromaKey({"key_color": "#00ff00", "output_mode": "BGRA_TRANSPARENT"}).compute(greenscreen_bgr)
        assert res.shape == (32, 32, 4)
        assert res[0, 0, 3] == 0
        assert res[16, 16, 3] == 255

    def test_mask_and_despill_black_modes(self, greenscreen_bgr: np.ndarray):
        mask = ChromaKey({"key_color": "#00ff00", "output_mode": "MASK"}).compute(greenscreen_bgr)
        assert mask.shape == (32, 32)
        assert mask[0, 0] == 0
        assert mask[16, 16] == 255

        black = ChromaKey({"key_color": "#00ff00", "output_mode": "DESPILL_BLACK", "feather": 2}).compute(
            greenscreen_bgr
        )
        assert black.shape == greenscreen_bgr.shape
        assert np.all(black[0, 0] == 0)
        assert np.any(black[16, 16] > 0)

    def test_grayscale_passthrough_and_bgra_alpha_merge(self, bgra_image: np.ndarray):
        gray = np.full((16, 16), 120, dtype=np.uint8)
        np.testing.assert_array_equal(ChromaKey({}).compute(gray), gray)

        res_bgra = ChromaKey({"key_color": "#00ff00", "output_mode": "BGRA_TRANSPARENT"}).compute(bgra_image)
        assert res_bgra.shape == (32, 32, 4)
        assert res_bgra[0, 0, 3] == 0
        assert res_bgra[16, 16, 3] == 240

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            ChromaKey({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            ChromaKey({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize("output_mode", ["BGRA_TRANSPARENT", "MASK", "DESPILL_BLACK"])
    def test_exporter_parity(self, greenscreen_bgr: np.ndarray, bgra_image: np.ndarray, output_mode: str):
        params = {
            "key_color": "#00ff00",
            "hue_tolerance": 18,
            "min_saturation": 40,
            "min_value": 40,
            "feather": 3,
            "output_mode": output_mode,
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="imageconversions_chromakey", params=params)])
        assert warnings == []
        assert "cv2.COLOR_BGR2HSV" in code

        for img in (greenscreen_bgr, bgra_image):
            expected = ChromaKey(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, greenscreen_bgr: np.ndarray):
        params = {
            "key_color": "#00ff00",
            "hue_tolerance": "30.0",
            "min_saturation": "50.0",
            "min_value": "Infinity",
            "feather": "4.0",
            "output_mode": "DESPILL_BLACK",
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="imageconversions_chromakey", params=params)])
        assert warnings == []
        expected = ChromaKey(params).compute(greenscreen_bgr)
        actual = _run_exported_pipeline(code, greenscreen_bgr.copy())
        np.testing.assert_array_equal(actual, expected)

    def test_graph_validator_chromakey_output_channels(self):
        from app.models.graph import PipelineGraph
        from app.services.graph_engine import GraphTypeError, compile_graph

        # BGR -> ChromaKey(MASK) -> Otsu (expects 1ch) succeeds
        mask_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "ck", "type": "imageconversions_chromakey", "params": {"output_mode": "MASK"}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "ck"},
                    {"from": "ck", "to": "otsu"},
                ],
            }
        )
        steps = compile_graph(mask_graph, input_channels=3)
        assert [s.type for s in steps] == [
            "basic_readimage",
            "imageconversions_chromakey",
            "thresholding_otsuthreshold",
        ]

        # BGR -> ChromaKey(BGRA_TRANSPARENT) -> Otsu fails (outputs 4ch)
        bgra_graph = PipelineGraph.model_validate(
            {
                "nodes": [
                    {"id": "read", "type": "basic_readimage", "params": {}},
                    {"id": "ck", "type": "imageconversions_chromakey", "params": {"output_mode": "BGRA_TRANSPARENT"}},
                    {"id": "otsu", "type": "thresholding_otsuthreshold", "params": {}},
                ],
                "edges": [
                    {"from": "read", "to": "ck"},
                    {"from": "ck", "to": "otsu"},
                ],
            }
        )
        with pytest.raises(GraphTypeError):
            compile_graph(bgra_graph, input_channels=3)
