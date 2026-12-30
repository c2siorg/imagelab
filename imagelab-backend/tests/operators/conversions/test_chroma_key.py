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
        assert np.all(res[0, 0, :3] == 0)
        assert res[16, 16, 3] == 255

    def test_bgra_transparent_visible_after_jpeg_roundtrip(self, greenscreen_bgr: np.ndarray):
        import cv2

        res = ChromaKey({"key_color": "#00ff00", "output_mode": "BGRA_TRANSPARENT"}).compute(greenscreen_bgr)
        ok, buf = cv2.imencode(".jpeg", res)
        assert ok
        decoded = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        # Keyed green pixels must be removed (near black), not surviving green after JPEG drops alpha
        assert decoded[0, 0, 1] < 15
        # Foreground remains bright red
        assert decoded[16, 16, 2] > 180

    @pytest.mark.parametrize("key_color", ["#000000", "#808080", "#ffffff"])
    def test_achromatic_key_color_rejected(self, greenscreen_bgr: np.ndarray, key_color: str):
        with pytest.raises(ValueError, match="achromatic"):
            ChromaKey({"key_color": key_color}).compute(greenscreen_bgr)

        code, warnings = export_pipeline_to_python(
            [PipelineStep(type="imageconversions_chromakey", params={"key_color": key_color})]
        )
        assert warnings == []
        with pytest.raises(ValueError, match="achromatic"):
            _run_exported_pipeline(code, greenscreen_bgr.copy())

    def test_red_hue_wraparound_both_sides(self):
        import cv2

        # Build test strip with crimson-magenta (H near 173), red-orange (H near 5), and pure green (H=60)
        img = np.zeros((16, 24, 3), dtype=np.uint8)
        img[:, :8] = (60, 0, 255)  # Wraps below 0 (H ~ 173)
        img[:, 8:16] = (0, 40, 255)  # Slightly above 0 (H ~ 5)
        img[:, 16:] = (0, 255, 0)  # Green foreground (H = 60)

        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        assert hsv[8, 4, 0] >= 170
        assert 1 <= hsv[8, 12, 0] <= 10

        params = {"key_color": "#ff0000", "hue_tolerance": 12, "output_mode": "BGRA_TRANSPARENT"}
        res = ChromaKey(params).compute(img)
        assert res[8, 4, 3] == 0
        assert res[8, 12, 3] == 0
        assert res[8, 20, 3] == 255

        code, warnings = export_pipeline_to_python([PipelineStep(type="imageconversions_chromakey", params=params)])
        assert warnings == []
        np.testing.assert_array_equal(_run_exported_pipeline(code, img.copy()), res)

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
