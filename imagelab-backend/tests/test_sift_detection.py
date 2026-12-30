import cv2
import numpy as np
import pytest

from app.models.graph import PipelineGraph
from app.models.pipeline import PipelineStep
from app.operators.detection.sift_detection import SiftDetection
from app.operators.registry import OPERATOR_REGISTRY
from app.services.graph_engine import compile_graph
from app.services.python_exporter import export_pipeline_to_python
from tests.test_python_exporter import _run_exported_pipeline


def _textured_image(channels: int = 3) -> np.ndarray:
    img = np.zeros((96, 96, 3), dtype=np.uint8)
    cv2.rectangle(img, (16, 16), (48, 48), (255, 255, 255), -1)
    cv2.circle(img, (68, 68), 16, (200, 120, 40), -1)
    cv2.line(img, (10, 80), (85, 15), (50, 220, 180), 2)
    if channels == 1:
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if channels == 4:
        bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        bgra[:, :, 3] = 177
        return bgra
    return img


def test_sift_registered():
    assert OPERATOR_REGISTRY["detection_sift"] is SiftDetection


def test_sift_detects_keypoints_on_bgr():
    img = _textured_image(3)
    result = SiftDetection({"nfeatures": 100, "color": "#ff0000"}).compute(img)
    assert result.shape == (96, 96, 3)
    assert result.dtype == np.uint8
    assert not np.array_equal(result, img)


def test_sift_preserves_bgra_alpha_and_handles_grayscale():
    bgra = _textured_image(4)
    res_bgra = SiftDetection({}).compute(bgra)
    assert res_bgra.shape == (96, 96, 4)
    np.testing.assert_array_equal(res_bgra[:, :, 3], bgra[:, :, 3])

    gray_2d = _textured_image(1)
    res_2d = SiftDetection({}).compute(gray_2d)
    assert res_2d.shape == (96, 96, 3)

    gray_hw1 = gray_2d[:, :, np.newaxis]
    res_hw1 = SiftDetection({}).compute(gray_hw1)
    assert res_hw1.shape == (96, 96, 3)
    np.testing.assert_array_equal(res_2d, res_hw1)


def test_sift_invalid_inputs_raise():
    with pytest.raises(ValueError, match="invalid or empty"):
        SiftDetection({}).compute(np.array([], dtype=np.uint8))

    with pytest.raises(ValueError, match="uint8"):
        SiftDetection({}).compute(np.zeros((32, 32, 3), dtype=np.float32))


def test_sift_graph_compile_and_exporter_parity():
    graph = PipelineGraph(
        nodes=[
            {"id": "g1", "type": "imageconversions_grayimage", "params": {}},
            {"id": "s1", "type": "detection_sift", "params": {"nfeatures": 50, "color": "#00ff00"}},
        ],
        edges=[{"from": "g1", "to": "s1"}],
    )
    steps = compile_graph(graph, None, input_channels=3)
    assert [s.type for s in steps] == ["imageconversions_grayimage", "detection_sift"]

    img = _textured_image(3)
    params = {"nfeatures": 50, "nOctaveLayers": 3, "contrastThreshold": 0.04, "edgeThreshold": 10.0, "sigma": 1.6}
    expected = SiftDetection(params).compute(img.copy())
    code, unsupported = export_pipeline_to_python([PipelineStep(type="detection_sift", params=params)])
    assert unsupported == []
    exported = _run_exported_pipeline(code, img.copy())
    assert exported.shape == expected.shape
    np.testing.assert_array_equal(exported, expected)
