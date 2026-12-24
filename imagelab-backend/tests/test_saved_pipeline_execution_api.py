import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models.persistence import Pipeline, PipelineVersion
from app.utils.image import decode_base64_image


def _create_pipeline(
    session: Session,
    *,
    name: str,
    versions: list[dict],
    is_macro: bool = False,
) -> Pipeline:
    pipeline = Pipeline(name=name, is_macro=is_macro)
    session.add(pipeline)
    session.flush()
    for index, graph in enumerate(versions, start=1):
        session.add(
            PipelineVersion(
                pipeline_id=pipeline.id,
                version_number=index,
                workspace_json={},
                pipeline_json=graph,
            )
        )
    session.commit()
    return pipeline


def test_execute_saved_pipeline_executes_latest_version(client: TestClient, session: Session, sample_image_b64: str):
    pipeline = _create_pipeline(
        session,
        name="Latest Version Pipeline",
        versions=[
            {"nodes": [{"id": "inv", "type": "imageconversions_invertimage"}], "edges": []},
            {"nodes": [{"id": "gray", "type": "imageconversions_grayimage"}], "edges": []},
        ],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["step_results"][0]["type"] == "imageconversions_grayimage"
    assert decode_base64_image(data["image"]).ndim == 2


def test_execute_saved_pipeline_executes_requested_version(client: TestClient, session: Session, sample_image_b64: str):
    pipeline = _create_pipeline(
        session,
        name="Versioned Pipeline",
        versions=[
            {"nodes": [{"id": "inv", "type": "imageconversions_invertimage"}], "edges": []},
            {"nodes": [{"id": "gray", "type": "imageconversions_grayimage"}], "edges": []},
        ],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions?version_number=1",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["step_results"][0]["type"] == "imageconversions_invertimage"
    assert decode_base64_image(data["image"]).ndim == 3


def test_execute_saved_pipeline_returns_404_for_missing_pipeline(client: TestClient, sample_image_b64: str):
    response = client.post(
        f"/api/v1/pipelines/{uuid.uuid4()}/executions",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Pipeline not found"


def test_execute_saved_pipeline_returns_404_for_missing_version(
    client: TestClient, session: Session, sample_image_b64: str
):
    pipeline = _create_pipeline(
        session,
        name="Only One Version",
        versions=[{"nodes": [{"id": "inv", "type": "imageconversions_invertimage"}], "edges": []}],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions?version_number=99",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Version 99 not found for this pipeline"


def test_execute_saved_pipeline_does_not_execute_macros(client: TestClient, session: Session, sample_image_b64: str):
    macro = _create_pipeline(
        session,
        name="A Macro",
        is_macro=True,
        versions=[{"nodes": [{"id": "inv", "type": "imageconversions_invertimage"}], "edges": []}],
    )

    response = client.post(
        f"/api/v1/pipelines/{macro.id}/executions",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Pipeline not found"


def test_execute_saved_pipeline_rejects_invalid_image(client: TestClient, session: Session):
    pipeline = _create_pipeline(
        session,
        name="Invalid Image Pipeline",
        versions=[{"nodes": [{"id": "inv", "type": "imageconversions_invertimage"}], "edges": []}],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions",
        json={"image": "not-valid-base64", "image_format": "png"},
    )

    assert response.status_code == 400
    assert response.json()["success"] is False


@pytest.mark.parametrize(
    "pipeline_json",
    [
        {},
        {"foo": 1},
        {"nodes": None},
        {"steps": 5},
    ],
)
def test_execute_saved_pipeline_rejects_malformed_stored_graphs(
    client: TestClient, session: Session, sample_image_b64: str, pipeline_json
):
    pipeline = _create_pipeline(
        session,
        name="Malformed Graph Pipeline",
        versions=[pipeline_json],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 400
    data = response.json()
    assert data["success"] is False
    assert data["execution_id"] == ""
    assert data["error"].startswith("Invalid saved pipeline:")
    assert data["step"] == 0
    assert data["timings"] == {"total_ms": 0, "steps": []}
    assert data["step_results"] == []


def test_execute_saved_pipeline_accepts_legacy_step_versions(
    client: TestClient, session: Session, sample_image_b64: str
):
    pipeline = _create_pipeline(
        session,
        name="Legacy Steps Pipeline",
        versions=[
            {
                "steps": [
                    {"type": "imageconversions_invertimage", "block_id": "inv", "params": {}},
                ],
            }
        ],
    )

    response = client.post(
        f"/api/v1/pipelines/{pipeline.id}/executions",
        json={"image": sample_image_b64, "image_format": "png"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["step_results"][0]["type"] == "imageconversions_invertimage"
