import ast
import json
import sys
import types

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

    setup_src = "".join(nb["cells"][1]["source"])
    assert "%pip install" in setup_src

    pipeline_src = "".join(nb["cells"][2]["source"])
    assert 'if __name__ == "__main__":' not in pipeline_src
    assert "def run_pipeline(" in pipeline_src


def test_strip_cli_main_handles_marker_in_pipeline_name():
    payload = {
        "pipeline_name": 'Name with if __name__ == "__main__": inside',
        "pipeline": [{"type": "imageconversions_grayimage", "params": {}}],
    }
    response = client.post("/api/v1/pipeline/export-notebook", json=payload)
    assert response.status_code == 200
    nb = json.loads(response.json()["code"])
    pipeline_src = "".join(nb["cells"][2]["source"])
    assert "def run_pipeline(" in pipeline_src
    assert "def process_image(" in pipeline_src

    runner_src = "".join(nb["cells"][3]["source"])
    assert "process_image(" in runner_src
    ast.parse(pipeline_src, feature_version=(3, 10))
    ast.parse(runner_src, feature_version=(3, 10))


def test_exported_notebook_cells_execute_end_to_end(tmp_path, monkeypatch):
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

    fake_plt = types.SimpleNamespace(
        figure=lambda *a, **kw: None,
        imshow=lambda *a, **kw: None,
        axis=lambda *a, **kw: None,
        title=lambda *a, **kw: None,
        show=lambda *a, **kw: None,
    )
    fake_mpl = types.ModuleType("matplotlib")
    fake_mpl.pyplot = fake_plt
    monkeypatch.setitem(sys.modules, "matplotlib", fake_mpl)
    monkeypatch.setitem(sys.modules, "matplotlib.pyplot", fake_plt)

    ns: dict = {}
    exec("".join(nb["cells"][2]["source"]), ns)
    exec("".join(nb["cells"][3]["source"]), ns)

    assert out_path.exists()
    written = cv2.imread(str(out_path), cv2.IMREAD_UNCHANGED)
    assert written is not None
    assert written.shape == (16, 16)
