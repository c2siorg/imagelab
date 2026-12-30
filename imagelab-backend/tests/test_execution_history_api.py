from fastapi.testclient import TestClient

EXECUTE_URL = "/api/v1/pipeline/executions"
HISTORY_URL = "/api/v1/executions"
GRAY_STEP = {"type": "imageconversions_grayimage", "block_id": "gray-block", "params": {}}


def _execute(client: TestClient, image_b64: str, steps: list[dict]):
    return client.post(
        EXECUTE_URL,
        json={"image": image_b64, "image_format": "png", "pipeline": steps},
    )


def test_successful_execution_is_recorded(client: TestClient, sample_image_b64: str):
    execution = _execute(client, sample_image_b64, [GRAY_STEP])
    assert execution.status_code == 200
    execution_id = execution.json()["execution_id"]

    listing = client.get(HISTORY_URL)
    assert listing.status_code == 200
    page = listing.json()
    assert page["total"] == 1
    assert page["limit"] == 20
    assert page["offset"] == 0
    item = page["items"][0]
    assert item["execution_id"] == execution_id
    assert item["success"] is True
    assert item["error"] is None
    assert item["image_format"] == "png"
    assert item["duration_ms"] is not None

    detail = client.get(f"{HISTORY_URL}/{execution_id}")
    assert detail.status_code == 200
    data = detail.json()
    assert data["request"]["pipeline"][0]["type"] == "imageconversions_grayimage"
    assert "image" not in data["request"]
    assert data["timings"]["steps"][0]["operator_type"] == "imageconversions_grayimage"
    step = data["step_results"][0]
    assert step["block_id"] == "gray-block"
    assert step["success"] is True
    assert step["has_full_image"] is False
    assert "thumbnail" not in step


def test_failed_pipeline_response_is_recorded(client: TestClient, sample_image_b64: str):
    unknown = {"type": "not_a_real_operator", "block_id": "bad-block", "params": {}}
    execution = _execute(client, sample_image_b64, [unknown])
    assert execution.status_code == 200
    data = execution.json()
    assert data["success"] is False

    detail = client.get(f"{HISTORY_URL}/{data['execution_id']}")
    assert detail.status_code == 200
    history = detail.json()
    assert history["success"] is False
    assert "not_a_real_operator" in history["error"]
    assert history["error_block_id"] == "bad-block"
    assert history["step_results"][0]["success"] is False


def test_execution_that_raises_is_recorded(client: TestClient, sample_image_b64: str):
    median_step = {
        "type": "blurring_applymedianblur",
        "block_id": "median-block",
        "params": {"kernelSize": 1},
    }
    execution = _execute(client, sample_image_b64, [GRAY_STEP, median_step])
    assert execution.status_code == 200
    data = execution.json()
    assert data["success"] is False

    detail = client.get(f"{HISTORY_URL}/{data['execution_id']}")
    assert detail.status_code == 200
    history = detail.json()
    assert history["success"] is False
    assert history["step"] == 2
    assert history["error_block_id"] == "median-block"
    assert [step["success"] for step in history["step_results"]] == [True, False]


def test_history_is_paginated_and_can_filter_by_success(client: TestClient, sample_image_b64: str):
    first_id = _execute(client, sample_image_b64, [GRAY_STEP]).json()["execution_id"]
    _execute(client, sample_image_b64, [GRAY_STEP])
    failed_id = _execute(
        client, sample_image_b64, [{"type": "not_a_real_operator", "block_id": "bad", "params": {}}]
    ).json()["execution_id"]

    page = client.get(HISTORY_URL, params={"limit": 2, "offset": 1})
    assert page.status_code == 200
    data = page.json()
    assert data["total"] == 3
    assert data["limit"] == 2
    assert data["offset"] == 1
    assert len(data["items"]) == 2

    failed = client.get(HISTORY_URL, params={"success": "false"})
    assert failed.status_code == 200
    failed_data = failed.json()
    assert failed_data["total"] == 1
    assert failed_data["items"][0]["execution_id"] == failed_id

    successful = client.get(HISTORY_URL, params={"success": "true", "limit": 100})
    assert successful.status_code == 200
    successful_ids = {item["execution_id"] for item in successful.json()["items"]}
    assert first_id in successful_ids
    assert failed_id not in successful_ids


def test_execution_history_can_be_deleted(client: TestClient, sample_image_b64: str):
    execution_id = _execute(client, sample_image_b64, [GRAY_STEP]).json()["execution_id"]

    deleted = client.delete(f"{HISTORY_URL}/{execution_id}")
    assert deleted.status_code == 204
    assert client.get(f"{HISTORY_URL}/{execution_id}").status_code == 404
    assert client.get(HISTORY_URL).json()["total"] == 0


def test_execution_history_missing_record_returns_404(client: TestClient):
    assert client.get(f"{HISTORY_URL}/does-not-exist").status_code == 404


def test_execution_history_clear_filtered_and_all(client: TestClient, sample_image_b64: str):
    _execute(client, sample_image_b64, [GRAY_STEP])
    _execute(client, sample_image_b64, [GRAY_STEP])
    _execute(client, sample_image_b64, [{"type": "not_a_real_operator", "block_id": "bad", "params": {}}])

    cleared_failed = client.delete(HISTORY_URL, params={"success": "false"})
    assert cleared_failed.status_code == 200
    assert cleared_failed.json() == {"deleted": 1}
    assert client.get(HISTORY_URL).json()["total"] == 2

    cleared_all = client.delete(HISTORY_URL)
    assert cleared_all.status_code == 200
    assert cleared_all.json() == {"deleted": 2}
    assert client.get(HISTORY_URL).json()["total"] == 0

    cleared_empty = client.delete(HISTORY_URL)
    assert cleared_empty.status_code == 200
    assert cleared_empty.json() == {"deleted": 0}
    assert client.delete(f"{HISTORY_URL}/does-not-exist").status_code == 404
