import cv2
import numpy as np
import pytest

from app.operators.geometric.polar_warp import PolarWarp
from app.services.python_exporter.generator import PipelineStep, export_pipeline_to_python


def _run_exported_pipeline(code: str, image: np.ndarray) -> np.ndarray:
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    return namespace["run_pipeline"](image)


class TestPolarWarp:
    @pytest.fixture
    def ring_bgr(self) -> np.ndarray:
        img = np.zeros((64, 64, 3), dtype=np.uint8)
        cv2.circle(img, (32, 32), 20, (0, 220, 255), 3)
        return img

    @pytest.fixture
    def bgra_image(self, ring_bgr: np.ndarray) -> np.ndarray:
        alpha = np.full((64, 64, 1), 210, dtype=np.uint8)
        return np.concatenate([ring_bgr, alpha], axis=2)

    def test_linear_and_log_polar_outputs(self, ring_bgr: np.ndarray):
        lin = PolarWarp({"mode": "LINEAR_POLAR", "direction": "FORWARD"}).compute(ring_bgr)
        logp = PolarWarp({"mode": "LOG_POLAR", "direction": "FORWARD"}).compute(ring_bgr)
        assert lin.shape == ring_bgr.shape
        assert logp.shape == ring_bgr.shape
        assert lin.dtype == np.uint8
        assert int(lin.max()) > 0
        assert not np.array_equal(lin, logp)

    @pytest.mark.parametrize("mode", ["LINEAR_POLAR", "LOG_POLAR"])
    def test_inverse_warp_uniform_input_has_no_angle_seam(self, mode: str):
        # Uniform 200-valued 64x64 input must stay 200 everywhere inside the mapped radius
        # (including row 31 just above the positive x-axis, where BORDER_CONSTANT created a seam).
        h, w = 64, 64
        uniform = np.full((h, w), 200, dtype=np.uint8)
        params = {
            "mode": mode,
            "direction": "INVERSE",
            "center_x_pct": 50.0,
            "center_y_pct": 50.0,
            "max_radius_pct": 50.0,
        }
        out = PolarWarp(params).compute(uniform)
        assert out.shape == (h, w)

        xs = np.arange(w, dtype=np.float32)[np.newaxis, :] - 32.0
        ys = np.arange(h, dtype=np.float32)[:, np.newaxis] - 32.0
        r = np.hypot(xs, ys)
        if mode == "LOG_POLAR":
            map_x = np.log(r + 1.0) * (w / np.log(32.0 + 1.0))
        else:
            map_x = r * (w / 32.0)
        inside = map_x <= (w - 1)
        assert np.all(out[inside] == 200), f"min inside value was {int(out[inside].min())}"
        assert np.all(out[31, inside[31]] == 200)

        code, warnings = export_pipeline_to_python([PipelineStep(type="geometric_polarwarp", params=params)])
        assert warnings == []
        exported = _run_exported_pipeline(code, uniform.copy())
        np.testing.assert_array_equal(exported, out)

    def test_preserves_channel_layouts(self, ring_bgr: np.ndarray, bgra_image: np.ndarray):
        gray_2d = cv2.cvtColor(ring_bgr, cv2.COLOR_BGR2GRAY)
        gray_3d = gray_2d[:, :, np.newaxis]

        res_2d = PolarWarp({}).compute(gray_2d)
        assert res_2d.shape == (64, 64)

        res_3d = PolarWarp({}).compute(gray_3d)
        assert res_3d.shape == (64, 64, 1)
        np.testing.assert_array_equal(res_3d[:, :, 0], res_2d)

        res_bgra = PolarWarp({}).compute(bgra_image)
        assert res_bgra.shape == (64, 64, 4)

    def test_invalid_inputs_raise(self):
        with pytest.raises(ValueError, match="invalid or empty"):
            PolarWarp({}).compute(np.array([], dtype=np.uint8))

        with pytest.raises(ValueError, match="channels"):
            PolarWarp({}).compute(np.zeros((16, 16, 2), dtype=np.uint8))

    @pytest.mark.parametrize(
        "mode,direction",
        [("LINEAR_POLAR", "FORWARD"), ("LOG_POLAR", "INVERSE")],
    )
    def test_exporter_parity(self, ring_bgr: np.ndarray, bgra_image: np.ndarray, mode: str, direction: str):
        params = {
            "mode": mode,
            "direction": direction,
            "center_x_pct": 50.0,
            "center_y_pct": 50.0,
            "max_radius_pct": 45.0,
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="geometric_polarwarp", params=params)])
        assert warnings == []
        assert "cv2.remap" in code

        for img in (ring_bgr, bgra_image, ring_bgr[:, :, :1]):
            expected = PolarWarp(params).compute(img)
            actual = _run_exported_pipeline(code, img.copy())
            assert actual.shape == expected.shape
            np.testing.assert_array_equal(actual, expected)

    def test_exporter_parity_saved_string_and_non_finite_params(self, ring_bgr: np.ndarray):
        params = {
            "mode": "LOG_POLAR",
            "direction": "FORWARD",
            "center_x_pct": "45.0",
            "center_y_pct": "Infinity",
            "max_radius_pct": "60.0",
        }
        code, warnings = export_pipeline_to_python([PipelineStep(type="geometric_polarwarp", params=params)])
        assert warnings == []
        expected = PolarWarp(params).compute(ring_bgr)
        actual = _run_exported_pipeline(code, ring_bgr.copy())
        np.testing.assert_array_equal(actual, expected)
