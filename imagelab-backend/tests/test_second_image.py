"""The optional second image: request field, executor and Python export."""

import base64

import cv2
import numpy as np
import pytest

from app.models.pipeline import PipelineRequest, PipelineStep
from app.services.pipeline_executor import execute_pipeline
from app.services.python_exporter.generator import export_pipeline_to_python

EXECUTE_URL = "/api/v1/pipeline/executions"


def _b64(image: np.ndarray) -> str:
    return base64.b64encode(cv2.imencode(".png", image)[1].tobytes()).decode()


def _decode(b64: str) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(base64.b64decode(b64), np.uint8), cv2.IMREAD_UNCHANGED)


def _scene() -> tuple[np.ndarray, np.ndarray]:
    """Two photos of the same scene; a 10x20 patch changed in the second."""
    before = np.full((40, 60, 3), 100, dtype=np.uint8)
    after = before.copy()
    after[10:20, 10:30] = 180
    return before, after


def _graph(*types: str) -> dict:
    ids = [f"n{i}" for i in range(len(types))]
    return {
        "nodes": [{"id": node_id, "type": node_type} for node_id, node_type in zip(ids, types, strict=True)],
        "edges": [{"from": a, "to": b} for a, b in zip(ids, ids[1:], strict=False)],
    }


DIFFERENCE = _graph("basic_readimage", "arithmetic_difference", "basic_writeimage")


def test_difference_shows_only_what_changed(client):
    before, after = _scene()

    response = client.post(
        EXECUTE_URL,
        json={"image": _b64(before), "second_image": _b64(after), "image_format": "png", "graph": DIFFERENCE},
    )

    body = response.json()
    assert body["success"] is True, body.get("error")
    result = _decode(body["image"])
    assert (result[10:20, 10:30] == 80).all()
    result[10:20, 10:30] = 0
    assert not result.any()


def test_block_that_needs_a_second_image_names_itself_when_none_is_sent(client):
    before, _ = _scene()

    response = client.post(EXECUTE_URL, json={"image": _b64(before), "image_format": "png", "graph": DIFFERENCE})

    body = response.json()
    assert body["success"] is False
    assert "needs a second image" in body["error"]
    assert body["step"] == 2


def test_second_image_that_cannot_be_decoded_is_reported(client):
    before, _ = _scene()

    response = client.post(
        EXECUTE_URL,
        json={"image": _b64(before), "second_image": "not-an-image", "image_format": "png", "graph": DIFFERENCE},
    )

    body = response.json()
    assert body["success"] is False
    assert body["error"].startswith("Failed to decode second image")


def test_pipelines_without_a_second_image_block_ignore_the_field(client):
    before, after = _scene()
    graph = _graph("basic_readimage", "imageconversions_invertimage", "basic_writeimage")

    with_second = client.post(
        EXECUTE_URL, json={"image": _b64(before), "second_image": _b64(after), "image_format": "png", "graph": graph}
    ).json()
    without = client.post(EXECUTE_URL, json={"image": _b64(before), "image_format": "png", "graph": graph}).json()

    assert with_second["success"] is True and without["success"] is True
    np.testing.assert_array_equal(_decode(with_second["image"]), _decode(without["image"]))


def test_second_image_reaches_a_block_inside_a_blend_branch():
    before, after = _scene()
    request = PipelineRequest(
        image=_b64(before),
        second_image=_b64(after),
        pipeline=[
            PipelineStep(
                type="macro_blend",
                params={"alpha": 1.0, "beta": 0.0},
                branches={"left": [{"type": "arithmetic_difference"}], "right": []},
            )
        ],
    )

    response = execute_pipeline(request)

    assert response.success is True, response.error
    assert (_decode(response.image)[10:20, 10:30] == 80).all()


def test_exported_script_takes_the_second_image_from_the_command_line(tmp_path):
    before, after = _scene()
    cv2.imwrite(str(tmp_path / "before.png"), before)
    cv2.imwrite(str(tmp_path / "after.png"), after)
    code, unsupported = export_pipeline_to_python([PipelineStep(type="arithmetic_difference")], "Spot the change")
    assert unsupported == []
    assert "--second" in code

    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)
    namespace["process_image"](str(tmp_path / "before.png"), str(tmp_path / "out.png"), str(tmp_path / "after.png"))

    expected = execute_pipeline(
        PipelineRequest(
            image=_b64(before), second_image=_b64(after), pipeline=[PipelineStep(type="arithmetic_difference")]
        )
    )
    np.testing.assert_array_equal(cv2.imread(str(tmp_path / "out.png"), cv2.IMREAD_UNCHANGED), _decode(expected.image))


def test_exported_script_without_the_second_image_fails_clearly():
    code, _ = export_pipeline_to_python([PipelineStep(type="arithmetic_difference")])
    namespace: dict = {}
    exec(compile(code, "<exported_script>", "exec"), namespace)

    with pytest.raises(ValueError, match="needs a second image"):
        namespace["run_pipeline"](np.zeros((4, 4, 3), dtype=np.uint8))


def test_scripts_without_a_second_image_block_have_no_second_input():
    code, _ = export_pipeline_to_python([PipelineStep(type="imageconversions_invertimage")])

    assert "--second" not in code
    assert "def read_image" not in code
    assert "def run_pipeline(image: np.ndarray) -> np.ndarray:" in code or "def run_pipeline(image):" in code


def test_template_matching_boxes_the_template_through_the_api(client):
    scene = np.random.default_rng(0).integers(0, 256, (40, 60, 3), dtype=np.uint8)
    template = scene[10:25, 30:50].copy()
    graph = _graph("basic_readimage", "detection_templatematch", "basic_writeimage")
    graph["nodes"][1]["params"] = {"thickness": 1}

    response = client.post(
        EXECUTE_URL,
        json={"image": _b64(scene), "second_image": _b64(template), "image_format": "png", "graph": graph},
    )

    body = response.json()
    assert body["success"] is True, body.get("error")
    result = _decode(body["image"])
    assert tuple(result[10, 30]) == (0, 255, 0)
    np.testing.assert_array_equal(result[12:22, 32:48], scene[12:22, 32:48])
