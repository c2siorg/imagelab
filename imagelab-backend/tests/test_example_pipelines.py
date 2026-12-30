"""Every example pipeline in the frontend's Examples gallery must run on the backend.

The graphs in fixtures/example_pipelines.json are written by the frontend test
tests/data/examplePipelines.test.ts from the examples themselves, so this test
fails when an operator change breaks an example.
"""

import base64
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

EXECUTE_URL = "/api/v1/pipeline/executions"
EXAMPLES = json.loads((Path(__file__).parent / "fixtures" / "example_pipelines.json").read_text())


@pytest.fixture(scope="module")
def photo_b64() -> str:
    # A small colour gradient with noise, so every step has edges and tones to work on
    rng = np.random.default_rng(0)
    image = np.zeros((120, 160, 3), dtype=np.uint8)
    image[:, :, 0] = np.linspace(0, 255, 160, dtype=np.uint8)
    image[:, :, 1] = np.linspace(0, 255, 120, dtype=np.uint8)[:, None]
    image = cv2.add(image, rng.integers(0, 40, image.shape, dtype=np.uint8))
    _, buffer = cv2.imencode(".png", image)
    return base64.b64encode(buffer.tobytes()).decode()


def test_there_are_examples():
    assert len(EXAMPLES) >= 1


@pytest.mark.parametrize("example", EXAMPLES, ids=[example["id"] for example in EXAMPLES])
def test_example_pipeline_runs(client, photo_b64, example):
    response = client.post(
        EXECUTE_URL,
        json={"image": photo_b64, "image_format": "png", "graph": example["graph"]},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True, body.get("error")
    assert body["image"]
