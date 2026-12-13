import json

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_export_notebook_endpoint_returns_valid_nbformat_with_cell_ids():
    payload = {
        "pipeline_name": 'My "Edge" & Blur\'s Pipeline',
        "pipeline": [
            {"type": "imageconversions_grayimage", "params": {}},
        ],
    }
    response = client.post("/api/v1/pipeline/export-notebook", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["filename"].endswith(".ipynb")

    nb = json.loads(data["code"])
    assert nb["nbformat"] == 4
    assert nb["nbformat_minor"] == 5
    assert len(nb["cells"]) == 4

    cell_ids = [c["id"] for c in nb["cells"]]
    assert all(isinstance(cid, str) and len(cid) > 0 for cid in cell_ids)
    assert len(set(cell_ids)) == len(cell_ids)

    pipeline_src = "".join(nb["cells"][2]["source"])
    assert 'if __name__ == "__main__":' not in pipeline_src
    assert "def run_pipeline(" in pipeline_src

    runner_src = "".join(nb["cells"][3]["source"])
    compile(pipeline_src, "<pipeline_cell>", "exec")
    compile(runner_src, "<runner_cell>", "exec")


def test_exported_notebook_pipeline_executes_on_fixture_image(tmp_path):
    in_path = tmp_path / "in.png"
    out_path = tmp_path / "out.png"
    cv2.imwrite(str(in_path), np.full((16, 16, 3), 120, dtype=np.uint8))

    payload = {
        "pipeline_name": "Grayscale Test",
        "input_filename": in_path.as_posix(),
        "output_filename": out_path.as_posix(),
        "pipeline": [
            {"type": "imageconversions_grayimage", "params": {}},
        ],
    }
    response = client.post("/api/v1/pipeline/export-notebook", json=payload)
    assert response.status_code == 200
    nb = json.loads(response.json()["code"])

    ns: dict = {}
    exec("".join(nb["cells"][2]["source"]), ns)
    img = cv2.imread(str(in_path))
    result = ns["run_pipeline"](img)
    assert result.shape == (16, 16)
