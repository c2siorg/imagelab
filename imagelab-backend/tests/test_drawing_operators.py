import cv2
import numpy as np
import pytest

from app.operators.drawing import MAX_THICKNESS
from app.operators.drawing.draw_arrow_line import DrawArrowLine
from app.operators.drawing.draw_circle import DrawCircle
from app.operators.drawing.draw_ellipse import DrawEllipse
from app.operators.drawing.draw_line import DrawLine
from app.operators.drawing.draw_rectangle import DrawRectangle
from app.operators.drawing.draw_text import DrawText


class TestDrawLine:
    def test_default_params_output_shape(self, color_image):
        result = DrawLine({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawLine({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawLine({"starting_point_x1": 0, "starting_point_y1": 0, "ending_point_x": 50, "ending_point_y": 50}).compute(
            color_image
        )
        np.testing.assert_array_equal(color_image, original)

    def test_line_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawLine(
            {
                "starting_point_x1": 0,
                "starting_point_y1": 50,
                "ending_point_x": 99,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 1,
            }
        ).compute(blank)
        assert result[50, :, :].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawLine(
            {
                "starting_point_x1": 0,
                "starting_point_y1": 50,
                "ending_point_x": 99,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 3,
            }
        ).compute(blank)
        assert result[50, 50, 2] > 0

    def test_grayscale_input(self, grayscale_image):
        result = DrawLine({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_grayscale_red_line_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawLine(
            {
                "starting_point_x1": 0,
                "starting_point_y1": 50,
                "ending_point_x": 99,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 3,
            }
        ).compute(gray)
        assert result[50, 50, 2] > 0

    def test_line_starting_point_without_1_fallback(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawLine(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 80,
                "ending_point_y": 80,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[10, 10, 2] > 0


class TestDrawCircle:
    def test_default_params_output_shape(self, color_image):
        result = DrawCircle({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawCircle({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawCircle({"center_point_x": 50, "center_point_y": 50, "radius": 20}).compute(color_image)
        np.testing.assert_array_equal(color_image, original)

    def test_circle_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawCircle(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "radius": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawCircle(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "radius": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_grayscale_input(self, grayscale_image):
        result = DrawCircle({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_negative_radius_is_clamped_to_zero(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        params = {
            "center_point_x": 50,
            "center_point_y": 50,
            "radius": -10,
            "rgbcolors_input": "#ff0000",
            "thickness": 1,
        }

        result = DrawCircle(params).compute(blank)
        expected = cv2.circle(blank.copy(), (50, 50), 0, (0, 0, 255), 1)

        np.testing.assert_array_equal(result, expected)

    def test_circle_zero_thickness_sanitized(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawCircle({"thickness": 0, "radius": 10, "center_point_x": 50, "center_point_y": 50}).compute(blank)
        assert result.shape == (100, 100, 3)
        assert result.max() > 0

    def test_circle_negative_thickness_filled(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawCircle({"thickness": -1, "radius": 10, "center_point_x": 50, "center_point_y": 50}).compute(blank)
        assert result.shape == (100, 100, 3)
        assert result.max() > 0

    def test_grayscale_red_circle_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawCircle(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "radius": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(gray)
        assert result[:, :, 2].max() > 0


class TestDrawEllipse:
    def test_default_params_output_shape(self, color_image):
        result = DrawEllipse({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawEllipse({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawEllipse({"center_point_x": 50, "center_point_y": 50, "width": 30, "height": 20}).compute(color_image)
        np.testing.assert_array_equal(color_image, original)

    def test_ellipse_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawEllipse(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "width": 30,
                "height": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawEllipse(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "width": 30,
                "height": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_axes_swap_bug(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawEllipse(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "height": 40,
                "width": 10,
                "rgbcolors_input": "#ffffff",
                "thickness": 1,
            }
        ).compute(blank)
        lit = np.argwhere(result[:, :, 0] > 0)
        row_span = lit[:, 0].max() - lit[:, 0].min()
        col_span = lit[:, 1].max() - lit[:, 1].min()
        assert row_span > col_span

    def test_grayscale_input(self, grayscale_image):
        result = DrawEllipse({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_grayscale_red_ellipse_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawEllipse(
            {
                "center_point_x": 50,
                "center_point_y": 50,
                "width": 30,
                "height": 20,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(gray)
        assert result[:, :, 2].max() > 0


class TestDrawRectangle:
    def test_default_params_output_shape(self, color_image):
        result = DrawRectangle({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawRectangle({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawRectangle(
            {"starting_point_x": 10, "starting_point_y": 10, "ending_point_x": 50, "ending_point_y": 50}
        ).compute(color_image)
        np.testing.assert_array_equal(color_image, original)

    def test_rectangle_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawRectangle(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 50,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawRectangle(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 50,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_grayscale_input(self, grayscale_image):
        result = DrawRectangle({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_grayscale_red_rectangle_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawRectangle(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 50,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(gray)
        assert result[:, :, 2].max() > 0

    def test_filled_rectangle_with_thickness_minus_one(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawRectangle(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 50,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": -1,
            }
        ).compute(blank)
        # Center inside the rectangle is solid red (BGR [0, 0, 255])
        assert (result[30, 30] == [0, 0, 255]).all()
        # Outside remains background black
        assert (result[5, 5] == [0, 0, 0]).all()

    def test_invalid_and_negative_thickness_fallback(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawRectangle(
            {
                "starting_point_x": 10,
                "starting_point_y": 10,
                "ending_point_x": 50,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": -5,
            }
        ).compute(blank)
        assert (result[10, 10] == [0, 0, 255]).all()
        # Interior is uncolored because thickness -5 was sanitized to 1 (outline only)
        assert (result[30, 30] == [0, 0, 0]).all()

    def test_malformed_params_graceful_defaults(self, color_image):
        result = DrawRectangle(
            {
                "starting_point_x": "invalid",
                "starting_point_y": None,
                "ending_point_x": [],
                "ending_point_y": {},
                "thickness": "not_an_int",
            }
        ).compute(color_image)
        assert result.shape == color_image.shape


class TestDrawArrowLine:
    def test_default_params_output_shape(self, color_image):
        result = DrawArrowLine({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawArrowLine({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawArrowLine(
            {"starting_point_x": 0, "starting_point_y": 50, "ending_point_x": 99, "ending_point_y": 50}
        ).compute(color_image)
        np.testing.assert_array_equal(color_image, original)

    def test_arrow_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawArrowLine(
            {
                "starting_point_x": 10,
                "starting_point_y": 50,
                "ending_point_x": 90,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawArrowLine(
            {
                "starting_point_x": 10,
                "starting_point_y": 50,
                "ending_point_x": 90,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_grayscale_input(self, grayscale_image):
        result = DrawArrowLine({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_grayscale_red_arrow_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawArrowLine(
            {
                "starting_point_x": 10,
                "starting_point_y": 50,
                "ending_point_x": 90,
                "ending_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "thickness": 2,
            }
        ).compute(gray)
        assert result[:, :, 2].max() > 0


class TestDrawText:
    def test_default_params_output_shape(self, color_image):
        result = DrawText({}).compute(color_image)
        assert result.shape == color_image.shape

    def test_output_is_uint8(self, color_image):
        result = DrawText({}).compute(color_image)
        assert result.dtype == np.uint8

    def test_does_not_modify_original(self, color_image):
        original = color_image.copy()
        DrawText({"draw_text": "Test", "starting_point_x": 10, "starting_point_y": 50}).compute(color_image)
        np.testing.assert_array_equal(color_image, original)

    def test_text_is_drawn(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawText(
            {
                "draw_text": "Test",
                "starting_point_x": 10,
                "starting_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "scale": 1,
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_custom_color_applied(self):
        blank = np.zeros((100, 100, 3), dtype=np.uint8)
        result = DrawText(
            {
                "draw_text": "Test",
                "starting_point_x": 10,
                "starting_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "scale": 1,
                "thickness": 2,
            }
        ).compute(blank)
        assert result[:, :, 2].max() > 0

    def test_empty_string_does_not_crash(self, color_image):
        result = DrawText({"draw_text": ""}).compute(color_image)
        assert result.shape == color_image.shape

    def test_custom_text_content(self, color_image):
        result1 = DrawText({"draw_text": "Hello", "starting_point_x": 10, "starting_point_y": 50}).compute(
            color_image.copy()
        )
        result2 = DrawText({"draw_text": "World", "starting_point_x": 10, "starting_point_y": 50}).compute(
            color_image.copy()
        )
        assert not np.array_equal(result1, result2)

    def test_grayscale_input(self, grayscale_image):
        result = DrawText({}).compute(grayscale_image)
        assert result.ndim == 3 and result.shape[2] == 3
        assert result.dtype == np.uint8

    def test_grayscale_red_text_visible(self):
        gray = np.zeros((100, 100), dtype=np.uint8)
        result = DrawText(
            {
                "draw_text": "Test",
                "starting_point_x": 10,
                "starting_point_y": 50,
                "rgbcolors_input": "#ff0000",
                "scale": 1,
                "thickness": 2,
            }
        ).compute(gray)
        assert result[:, :, 2].max() > 0


DRAWING_CASES = [
    (DrawLine, {"starting_point_x1": 10, "starting_point_y1": 50, "ending_point_x": 90, "ending_point_y": 50}),
    (DrawRectangle, {"starting_point_x": 10, "starting_point_y": 10, "ending_point_x": 90, "ending_point_y": 90}),
    (DrawCircle, {"center_point_x": 50, "center_point_y": 50, "radius": 30}),
    (DrawEllipse, {"center_point_x": 50, "center_point_y": 50, "width": 40, "height": 20}),
    (DrawArrowLine, {"starting_point_x": 10, "starting_point_y": 50, "ending_point_x": 90, "ending_point_y": 50}),
    (DrawText, {"draw_text": "Test", "starting_point_x": 10, "starting_point_y": 50}),
]


@pytest.mark.parametrize(("operator_cls", "params"), DRAWING_CASES, ids=[c[0].__name__ for c in DRAWING_CASES])
class TestDrawingChannels:
    PARAMS = {"rgbcolors_input": "#ff0000", "thickness": 3}

    def test_bgra_input_draws_opaque_shape(self, operator_cls, params):
        bgra = np.full((100, 100, 4), 200, dtype=np.uint8)
        bgra[:, :, 3] = 255
        result = operator_cls({**params, **self.PARAMS}).compute(bgra)
        assert result.shape == (100, 100, 4)
        drawn = np.any(result[:, :, :3] != 200, axis=2)
        assert drawn.any()
        assert (result[:, :, 3][drawn] == 255).all()
        assert (result.reshape(-1, 4) == [0, 0, 255, 255]).all(axis=1).any()

    def test_bgr_input_unchanged(self, operator_cls, params):
        bgr = np.full((100, 100, 3), 200, dtype=np.uint8)
        result = operator_cls({**params, **self.PARAMS}).compute(bgr)
        assert result.shape == (100, 100, 3)
        assert (result.reshape(-1, 3) == [0, 0, 255]).all(axis=1).any()

    def test_grayscale_input_unchanged(self, operator_cls, params):
        gray = np.full((100, 100), 200, dtype=np.uint8)
        result = operator_cls({**params, **self.PARAMS}).compute(gray)
        assert result.shape == (100, 100, 3)
        assert (result.reshape(-1, 3) == [0, 0, 255]).all(axis=1).any()

    def test_single_channel_3d_input_draws_in_color(self, operator_cls, params):
        gray3d = np.full((100, 100, 1), 200, dtype=np.uint8)
        result = operator_cls({**params, **self.PARAMS}).compute(gray3d)
        assert result.shape == (100, 100, 3)
        assert (result.reshape(-1, 3) == [0, 0, 255]).all(axis=1).any()


class TestDrawingThicknessLimit:
    @pytest.mark.parametrize("operator_cls", [DrawLine, DrawArrowLine, DrawCircle, DrawEllipse, DrawRectangle])
    def test_thickness_above_opencv_limit_is_clamped(self, operator_cls, color_image):
        result = operator_cls({"thickness": 40000}).compute(color_image)
        expected = operator_cls({"thickness": MAX_THICKNESS}).compute(color_image)
        np.testing.assert_array_equal(result, expected)
