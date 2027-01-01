import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import get_db
from app.main import app


@pytest.fixture(name="client")
def client_fixture():
    def failing_db():
        raise RuntimeError("Database connection refused")

    app.dependency_overrides[get_db] = failing_db
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.mark.parametrize("path", ["/api/v1/executions", "/api/pipelines/", "/api/v1/macros"])
def test_unhandled_500_includes_cors_headers_for_allowed_origin(client, path):
    allowed_origin = get_settings().cors_origins[0]
    res = client.get(path, headers={"Origin": allowed_origin})
    assert res.status_code == 500
    assert res.json()["error"] == "Internal Server Error"
    assert res.headers.get("access-control-allow-origin") == allowed_origin
    assert res.headers.get("access-control-allow-credentials") == "true"
    assert res.headers.get("vary") == "Origin"


def test_unhandled_500_omits_cors_headers_for_disallowed_origin(client):
    res = client.get("/api/pipelines/", headers={"Origin": "https://untrusted.example"})
    assert res.status_code == 500
    assert "access-control-allow-origin" not in res.headers
    assert "access-control-allow-credentials" not in res.headers


def test_unhandled_500_omits_cors_headers_without_origin(client):
    res = client.get("/api/pipelines/")
    assert res.status_code == 500
    assert "access-control-allow-origin" not in res.headers
