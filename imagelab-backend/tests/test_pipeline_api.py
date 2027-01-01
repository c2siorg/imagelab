EXECUTE_URL = "/api/v1/pipeline/executions"

GRAY_STEP = {"type": "imageconversions_grayimage", "params": {}}
GRAY_STEP_WITH_ID = {"type": "imageconversions_grayimage", "block_id": "gray-block", "params": {}}
BINARY_STEP = {"type": "imageconversions_graytobinary", "params": {"thresholdValue": 127, "maxValue": 255}}


def post(client, png_b64, pipeline):
    return client.post(EXECUTE_URL, json={"image": png_b64, "image_format": "png", "pipeline": pipeline})


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_legacy_execute_endpoint_removed(client, png_b64):
    r = client.post(
        "/api/pipeline/execute",
        json={"image": png_b64, "image_format": "png", "pipeline": [GRAY_STEP]},
    )
    assert r.status_code == 404


def test_single_step(client, png_b64):
    r = post(client, png_b64, [GRAY_STEP_WITH_ID])
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data["image"] is not None
    assert data["execution_id"] is not None
    assert data["step_results"][0]["block_id"] == "gray-block"
    assert data["step_results"][0]["thumbnail"] is not None


def test_multi_step(client, png_b64):
    r = post(client, png_b64, [GRAY_STEP, BINARY_STEP])
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data["image"] is not None


def test_empty_pipeline(client, png_b64):
    r = post(client, png_b64, [])
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_unknown_operator(client, png_b64):
    bad_step = {"type": "not_a_real_operator", "params": {}}
    r = post(client, png_b64, [bad_step])
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False
    assert "not_a_real_operator" in data["error"]


def test_invalid_base64(client):
    r = client.post(
        EXECUTE_URL, json={"image": "!!!not_valid_base64!!!", "image_format": "png", "pipeline": [GRAY_STEP]}
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False
    assert "Failed to decode image" in data["error"]


def test_missing_image_field(client):
    r = client.post(EXECUTE_URL, json={"image_format": "png", "pipeline": [GRAY_STEP]})
    assert r.status_code == 422
    assert "detail" in r.json()


def test_missing_pipeline_field(client):
    r = client.post(EXECUTE_URL, json={"image": "abc", "image_format": "png"})
    assert r.status_code == 422
    assert "detail" in r.json()


def test_large_pipeline(client, png_b64):
    # grayimage first, then many binary thresholds — each step works on a 2D image
    pipeline = [GRAY_STEP] + [BINARY_STEP] * 10
    r = post(client, png_b64, pipeline)
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_error_response_has_step(client, png_b64):
    bad_step = {"type": "not_a_real_operator", "params": {}}
    r = post(client, png_b64, [bad_step])
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False
    assert isinstance(data["step"], int)


def test_invalid_param_error_reports_failing_step_and_earlier_results(client, png_b64):
    median_step = {"type": "blurring_applymedianblur", "block_id": "median-block", "params": {"kernelSize": 1}}
    r = post(client, png_b64, [GRAY_STEP_WITH_ID, median_step])
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False
    assert data["step"] == 2
    assert data["error_block_id"] == "median-block"
    assert data["execution_id"]
    assert [result["block_id"] for result in data["step_results"]] == ["gray-block", "median-block"]
    assert data["step_results"][0]["success"] is True
    assert data["step_results"][1]["success"] is False


def test_execution_inspect_returns_full_image_and_analysis(client, png_b64):
    r = client.post(
        "/api/v1/pipeline/executions",
        json={"image": png_b64, "image_format": "png", "pipeline": [GRAY_STEP_WITH_ID]},
    )
    assert r.status_code == 200
    execution = r.json()
    inspect = client.get(
        f"/api/v1/pipeline/executions/{execution['execution_id']}/steps/inspect",
        params={"block_id": "gray-block"},
    )
    assert inspect.status_code == 200
    data = inspect.json()
    assert data["success"] is True
    assert data["block_id"] == "gray-block"
    assert data["image"] is not None
    assert data["analysis"]["width"] == 10
    assert data["analysis"]["height"] == 10
    assert data["histogram"]["bins"] == list(range(256))
    assert len(data["histogram"]["luminance"]) == 256
    assert data["histogram"]["red"] is None
    assert data["histogram"]["green"] is None
    assert data["histogram"]["blue"] is None


def test_execution_inspect_returns_rgb_histograms_for_color_steps(client, png_b64):
    color_step = {"type": "imageconversions_invertimage", "block_id": "color-block", "params": {}}
    r = client.post(
        "/api/v1/pipeline/executions",
        json={"image": png_b64, "image_format": "png", "pipeline": [color_step]},
    )
    assert r.status_code == 200
    execution = r.json()

    inspect = client.get(
        f"/api/v1/pipeline/executions/{execution['execution_id']}/steps/inspect",
        params={"block_id": "color-block"},
    )
    assert inspect.status_code == 200
    histogram = inspect.json()["histogram"]
    assert len(histogram["luminance"]) == 256
    assert len(histogram["red"]) == 256
    assert len(histogram["green"]) == 256
    assert len(histogram["blue"]) == 256


def test_execution_inspect_unknown_execution_returns_404(client):
    inspect = client.get(
        "/api/v1/pipeline/executions/not-real/steps/inspect",
        params={"block_id": "gray-block"},
    )
    assert inspect.status_code == 404


def test_execution_inspect_unknown_block_returns_404(client, png_b64):
    r = client.post(
        "/api/v1/pipeline/executions",
        json={"image": png_b64, "image_format": "png", "pipeline": [GRAY_STEP_WITH_ID]},
    )
    assert r.status_code == 200
    execution = r.json()
    inspect = client.get(
        f"/api/v1/pipeline/executions/{execution['execution_id']}/steps/inspect",
        params={"block_id": "not-a-real-block"},
    )
    assert inspect.status_code == 404


def test_execution_inspect_supports_block_ids_with_slashes(client, png_b64):
    step = {"type": "imageconversions_grayimage", "block_id": "block/with/slash", "params": {}}
    r = client.post(
        "/api/v1/pipeline/executions",
        json={"image": png_b64, "image_format": "png", "pipeline": [step]},
    )
    assert r.status_code == 200
    execution = r.json()
    inspect = client.get(
        f"/api/v1/pipeline/executions/{execution['execution_id']}/steps/inspect",
        params={"block_id": "block/with/slash"},
    )
    assert inspect.status_code == 200
    assert inspect.json()["block_id"] == "block/with/slash"


def test_execution_inspect_does_not_double_decode_block_id(client, png_b64):
    steps = [
        {"type": "imageconversions_grayimage", "block_id": "a/b", "params": {}},
        {"type": "imageconversions_invertimage", "block_id": "a%2Fb", "params": {}},
    ]
    r = client.post(
        "/api/v1/pipeline/executions",
        json={"image": png_b64, "image_format": "png", "pipeline": steps},
    )
    assert r.status_code == 200
    execution_id = r.json()["execution_id"]

    inspect = client.get(
        f"/api/v1/pipeline/executions/{execution_id}/steps/inspect",
        params={"block_id": "a%2Fb"},
    )
    assert inspect.status_code == 200
    data = inspect.json()
    assert data["block_id"] == "a%2Fb"
    assert data["type"] == "imageconversions_invertimage"


def test_pipeline_request_openapi_example_is_valid(client):
    """Ensure the Swagger UI example for PipelineRequest is valid and runnable."""

    from app.models.pipeline import PipelineRequest
    from app.operators.registry import OPERATOR_REGISTRY

    schema = PipelineRequest.model_json_schema()
    example = schema.get("example")
    assert example is not None, "PipelineRequest must define an OpenAPI 'example'"

    req = PipelineRequest.model_validate(example)
    assert req.pipeline, "Example pipeline should contain at least one step"

    for step in req.pipeline:
        assert step.type in OPERATOR_REGISTRY, f"Unknown operator in OpenAPI example: {step.type}"

    r = client.post(EXECUTE_URL, json=example)
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_pipeline_step_schema_has_descriptions():
    """Ensure PipelineStep fields include OpenAPI descriptions for Swagger UI."""
    from app.models.pipeline import PipelineStep

    schema = PipelineStep.model_json_schema()
    props = schema.get("properties") or schema["$defs"]["PipelineStep"]["properties"]
    for field_name in ("type", "block_id", "params", "branches", "macro_stack"):
        assert props[field_name].get("description"), f"PipelineStep.{field_name} is missing a description"
