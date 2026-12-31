import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.drawing.draw_text import DrawText
from app.services.python_exporter.generator import export_pipeline_to_python


class TestDrawTextDefaultY:
    def test_default_params_render_visible_text(self):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        result = DrawText(params={}).compute(img)
        assert not np.array_equal(result, img), "DrawText with default params must render visible text"


class TestDrawTextOutputShape:
    def test_output_shape_matches_input(self):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        result = DrawText(params={}).compute(img)
        assert result.shape == img.shape

    def test_does_not_mutate_input(self):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        original = img.copy()
        DrawText(params={}).compute(img)
        np.testing.assert_array_equal(img, original)


class TestDrawTextParams:
    def test_custom_text_renders(self):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        result = DrawText(params={"draw_text": "Hello", "starting_point_y": 50}).compute(img)
        assert not np.array_equal(result, img)

    def test_scale_two_default_y_renders_visible(self):
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        result = DrawText(params={"scale": 2}).compute(img)
        assert not np.array_equal(result, img), "scale=2 with default y must still render visible text"


class TestDrawTextUnsupportedCharacters:
    @pytest.mark.parametrize("text", ["Café", "20°C", "नमस्ते", "你好", "two\nlines"])
    def test_text_the_font_cannot_draw_is_rejected(self, text):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        with pytest.raises(ValueError, match="can't draw these characters"):
            DrawText(params={"draw_text": text}).compute(img)

    def test_error_names_each_character_once(self):
        img = np.zeros((100, 200, 3), dtype=np.uint8)
        with pytest.raises(ValueError, match="characters: '°'\\. Use"):
            DrawText(params={"draw_text": "20°C to 25°C"}).compute(img)

    def test_all_printable_ascii_is_allowed(self):
        img = np.zeros((100, 2000, 3), dtype=np.uint8)
        text = "".join(chr(code) for code in range(32, 127))
        result = DrawText(params={"draw_text": text, "starting_point_y": 50}).compute(img)
        assert not np.array_equal(result, img)

    def test_exported_script_skips_the_step_with_a_warning(self):
        step = PipelineStep(type="drawingoperations_drawtext", params={"draw_text": "20°C"})
        code, unsupported = export_pipeline_to_python([step])
        assert unsupported == ["drawingoperations_drawtext"]
        assert "cv2.putText" not in code
        compile(code, "<script>", "exec")
