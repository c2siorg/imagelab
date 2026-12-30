import ast

import cv2
import numpy as np
import pytest

from app.models.pipeline import PipelineStep
from app.operators.geometric.perspective_transform import (
    PerspectiveTransform,
    _has_collinear_triplet,
)
from app.services.python_exporter.generator import export_pipeline_to_python


def _make_test_image(channels: int = 3) -> np.ndarray:
    """Generate a 200x200 image with distinct geometric patterns."""
    if channels == 1:
        img = np.zeros((200, 200), dtype=np.uint8)
        cv2.rectangle(img, (40, 40), (160, 160), 200, -1)
        cv2.circle(img, (100, 100), 30, 100, -1)
        return img

    img = np.zeros((200, 200, channels), dtype=np.uint8)
    img[:, :, 0] = 50
    if channels >= 3:
        img[:, :, 1] = 100
        img[:, :, 2] = 150
        cv2.rectangle(img, (40, 40), (160, 160), (255, 255, 255) if channels == 3 else (255, 255, 255, 255), -1)
        cv2.circle(img, (100, 100), 30, (0, 0, 255) if channels == 3 else (0, 0, 255, 255), -1)
    if channels == 4:
        img[:, :, 3] = 180  # semi-transparent
    return img


class TestPerspectiveTransform:
    def test_identity_default_mapping(self):
        img = _make_test_image(3)
        res = PerspectiveTransform({}).compute(img)
        assert res.shape == (200, 200, 3)
        # Default mapping maps all 4 corners to themselves, yielding identity
        assert np.array_equal(res, img)

    def test_quadrilateral_warp(self):
        img = _make_test_image(3)
        # Warp full rectangle to trapezoid
        params = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 199,
            "src_y2": 0,
            "src_x3": 199,
            "src_y3": 199,
            "src_x4": 0,
            "src_y4": 199,
            "dst_x1": 30,
            "dst_y1": 20,
            "dst_x2": 170,
            "dst_y2": 20,
            "dst_x3": 199,
            "dst_y3": 199,
            "dst_x4": 0,
            "dst_y4": 199,
        }
        res = PerspectiveTransform(params).compute(img)
        assert res.shape == (200, 200, 3)
        assert not np.array_equal(res, img)
        # Outside the warped trapezoid should be black border (0, 0, 0)
        assert np.array_equal(res[0, 0], [0, 0, 0])

    def test_custom_output_dimensions(self):
        img = _make_test_image(3)
        params = {
            "output_width": 320,
            "output_height": 240,
        }
        res = PerspectiveTransform(params).compute(img)
        assert res.shape == (240, 320, 3)

    def test_grayscale_2d_and_3d_single_channel(self):
        gray2d = _make_test_image(1)
        res2d = PerspectiveTransform({}).compute(gray2d)
        assert res2d.shape == (200, 200)
        assert res2d.ndim == 2

        gray3d = gray2d[:, :, np.newaxis]
        res3d = PerspectiveTransform({}).compute(gray3d)
        assert res3d.shape == (200, 200, 1)

    def test_bgra_4_channel_preserves_channels(self):
        bgra = _make_test_image(4)
        res = PerspectiveTransform({}).compute(bgra)
        assert res.shape == (200, 200, 4)
        assert np.array_equal(res, bgra)

    def test_collinear_source_points_returns_unmodified(self):
        img = _make_test_image(3)
        # Top 3 points lie on the same horizontal line (y = 0)
        params = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 50,
            "src_y2": 0,
            "src_x3": 100,
            "src_y3": 0,
            "src_x4": 0,
            "src_y4": 100,
        }
        res = PerspectiveTransform(params).compute(img)
        assert np.array_equal(res, img)

    def test_collinear_destination_points_returns_unmodified(self):
        img = _make_test_image(3)
        params = {
            "dst_x1": 10,
            "dst_y1": 10,
            "dst_x2": 50,
            "dst_y2": 50,
            "dst_x3": 90,
            "dst_y3": 90,
            "dst_x4": 0,
            "dst_y4": 100,
        }
        res = PerspectiveTransform(params).compute(img)
        assert np.array_equal(res, img)

    def test_collinear_helper(self):
        good = np.float32([(0, 0), (100, 0), (100, 100), (0, 100)])
        assert not _has_collinear_triplet(good)

        bad = np.float32([(0, 0), (50, 0), (100, 0), (0, 100)])
        assert _has_collinear_triplet(bad)

    def test_tiny_image_boundary(self):
        tiny = np.zeros((1, 1, 3), dtype=np.uint8)
        res = PerspectiveTransform({}).compute(tiny)
        assert np.array_equal(res, tiny)

    def test_invalid_empty_image_raises_error(self):
        with pytest.raises(ValueError, match="invalid or empty image"):
            PerspectiveTransform({}).compute(np.array([], dtype=np.uint8))

    def test_invalid_none_image_raises_error(self):
        with pytest.raises(ValueError, match="invalid or empty image"):
            PerspectiveTransform({}).compute(None)

    def test_invalid_dimensions_raises_error(self):
        with pytest.raises(ValueError, match="expects a 2-D or 3-D image"):
            PerspectiveTransform({}).compute(np.zeros((10, 10, 2, 2), dtype=np.uint8))

    def test_frontend_default_params_preserves_dimensions_and_image(self):
        # Frontend defaults send output_width=0, output_height=0 and 200-based coords
        # On a non-200x200 image (e.g. 120x240), it must preserve input dimensions and identity
        img = np.zeros((120, 240, 3), dtype=np.uint8)
        img[20:100, 30:200] = [100, 150, 200]
        frontend_defaults = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 200,
            "src_y2": 0,
            "src_x3": 200,
            "src_y3": 200,
            "src_x4": 0,
            "src_y4": 200,
            "dst_x1": 0,
            "dst_y1": 0,
            "dst_x2": 200,
            "dst_y2": 0,
            "dst_x3": 200,
            "dst_y3": 200,
            "dst_x4": 0,
            "dst_y4": 200,
            "output_width": 0,
            "output_height": 0,
        }
        res = PerspectiveTransform(frontend_defaults).compute(img)
        assert res.shape == (120, 240, 3)
        np.testing.assert_array_equal(res, img)

    def test_python_exporter_perspective_transform(self):
        params = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 199,
            "src_y2": 0,
            "src_x3": 199,
            "src_y3": 199,
            "src_x4": 0,
            "src_y4": 199,
            "dst_x1": 20,
            "dst_y1": 10,
            "dst_x2": 180,
            "dst_y2": 10,
            "dst_x3": 199,
            "dst_y3": 199,
            "dst_x4": 0,
            "dst_y4": 199,
            "output_width": 250,
            "output_height": 220,
        }
        steps = [PipelineStep(type="geometric_perspectivetransform", params=params)]
        code, unsupported = export_pipeline_to_python(steps, "input.png", "output.png")
        assert unsupported == []
        assert "cv2.getPerspectiveTransform" in code
        assert "cv2.warpPerspective" in code

        # 1. AST syntax parsing
        tree = ast.parse(code)
        assert isinstance(tree, ast.Module)

        # 2. Execution on BGR and compare with operator
        compiled = compile(code, "<string>", "exec")
        namespace = {}
        exec(compiled, namespace)
        assert "run_pipeline" in namespace
        run_fn = namespace["run_pipeline"]

        img = _make_test_image(3)
        res = run_fn(img.copy())
        expected = PerspectiveTransform(params).compute(img.copy())
        assert res.shape == (220, 250, 3)
        np.testing.assert_array_equal(res, expected)

        # 3. Test frontend defaults parity between exported script and operator
        frontend_defaults = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 200,
            "src_y2": 0,
            "src_x3": 200,
            "src_y3": 200,
            "src_x4": 0,
            "src_y4": 200,
            "dst_x1": 0,
            "dst_y1": 0,
            "dst_x2": 200,
            "dst_y2": 0,
            "dst_x3": 200,
            "dst_y3": 200,
            "dst_x4": 0,
            "dst_y4": 200,
            "output_width": 0,
            "output_height": 0,
        }
        code_def, _ = export_pipeline_to_python(
            [PipelineStep(type="geometric_perspectivetransform", params=frontend_defaults)]
        )
        ns_def = {}
        exec(compile(code_def, "<string>", "exec"), ns_def)
        res_def = ns_def["run_pipeline"](img.copy())
        expected_def = PerspectiveTransform(frontend_defaults).compute(img.copy())
        np.testing.assert_array_equal(res_def, expected_def)

        # 4. Collinear guard parity
        collinear_params = {
            "src_x1": 0,
            "src_y1": 0,
            "src_x2": 50,
            "src_y2": 0,
            "src_x3": 100,
            "src_y3": 0,
            "src_x4": 0,
            "src_y4": 100,
        }
        code_col, _ = export_pipeline_to_python(
            [PipelineStep(type="geometric_perspectivetransform", params=collinear_params)]
        )
        ns_col = {}
        exec(compile(code_col, "<string>", "exec"), ns_col)
        res_col = ns_col["run_pipeline"](img.copy())
        expected_col = PerspectiveTransform(collinear_params).compute(img.copy())
        np.testing.assert_array_equal(res_col, expected_col)

    @pytest.mark.parametrize("coord", ["src_x1", "dst_y2"])
    @pytest.mark.parametrize("bad_val", ["nan", "inf", "-inf", float("nan"), float("inf")])
    def test_nonfinite_points_fall_back_to_defaults_instead_of_blacking_out(self, coord: str, bad_val):
        img = np.full((64, 64, 3), 200, dtype=np.uint8)
        res = PerspectiveTransform({coord: bad_val}).compute(img)
        np.testing.assert_array_equal(res, img)

        code, warnings = export_pipeline_to_python(
            [PipelineStep(type="geometric_perspectivetransform", params={coord: bad_val})]
        )
        assert warnings == []
        ns: dict = {}
        exec(compile(code, "<string>", "exec"), ns)
        np.testing.assert_array_equal(ns["run_pipeline"](img.copy()), res)

    def test_collinear_helper_rejects_nonfinite_points(self):
        nonfinite = np.float32([(float("nan"), 0), (10, 0), (10, 10), (0, 10)])
        assert _has_collinear_triplet(nonfinite)
        infinite = np.float32([(float("inf"), 0), (10, 0), (10, 10), (0, 10)])
        assert _has_collinear_triplet(infinite)

    def test_output_memory_limit_guard(self):
        from app.exceptions import MemoryLimitExceededException

        bgra = np.zeros((32, 32, 4), dtype=np.uint8)
        with pytest.raises(MemoryLimitExceededException):
            PerspectiveTransform({"output_width": 10000, "output_height": 10000}).compute(bgra)
