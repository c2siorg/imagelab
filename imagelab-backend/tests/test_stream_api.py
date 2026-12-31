from collections import OrderedDict
from unittest.mock import patch

import numpy as np
import pytest
from fastapi import WebSocket

import app.routers.stream as stream_module
from app.models.graph import PipelineGraph
from app.models.stream import StreamFrameRequest
from app.services.stream_executor import execute_stream_frame
from app.utils.image import decode_base64_image, encode_image_base64


def _jpeg_b64(width: int = 32, height: int = 24) -> str:
    img = np.full((height, width, 3), (40, 120, 200), dtype=np.uint8)
    return encode_image_base64(img, "jpeg")


def test_stream_websocket_single_and_multi_frame_pipeline(client):
    b64 = _jpeg_b64()
    payload = {
        "image": b64,
        "image_format": "jpeg",
        "quality": 80,
        "pipeline": [{"type": "imageconversions_grayimage", "block_id": "g1", "params": {}}],
    }
    with client.websocket_connect("/api/v1/pipeline/stream") as ws:
        for _ in range(3):
            ws.send_json(payload)
            resp = ws.receive_json()
            assert resp["success"] is True
            assert resp["image_format"] == "jpeg"
            assert resp["latency_ms"] >= 0.0
            assert resp["error"] is None
            assert resp["error_block_id"] is None
            out = decode_base64_image(resp["image"])
            assert out.shape[:2] == (24, 32)


def test_stream_websocket_graph_mode_and_compile_cache(client):
    b64 = _jpeg_b64(40, 30)
    graph = {
        "nodes": [
            {"id": "read_1", "type": "basic_readimage", "params": {}},
            {"id": "blur_1", "type": "blurring_applyblur", "params": {"widthSize": 3, "heightSize": 3}},
        ],
        "edges": [{"from": "read_1", "to": "blur_1"}],
    }
    payload = {"image": f"data:image/jpeg;base64,{b64}", "image_format": "jpeg", "graph": graph}

    with patch(
        "app.services.stream_executor.compile_graph",
        wraps=__import__("app.services.graph_engine", fromlist=["compile_graph"]).compile_graph,
    ) as spy_compile:
        with client.websocket_connect("/api/v1/pipeline/stream") as ws:
            ws.send_json(payload)
            r1 = ws.receive_json()
            ws.send_json(payload)
            r2 = ws.receive_json()

        assert r1["success"] is True
        assert r2["success"] is True
        # Second identical graph + channel count should hit per-connection compile cache
        assert spy_compile.call_count == 1


def test_stream_websocket_recovers_after_operator_and_payload_errors(client):
    b64 = _jpeg_b64()
    with client.websocket_connect("/api/v1/pipeline/stream") as ws:
        # 1. Invalid JSON
        ws.send_text("{not valid json")
        r_bad_json = ws.receive_json()
        assert r_bad_json["success"] is False
        assert "Invalid stream frame payload" in r_bad_json["error"]

        # 2. Unknown operator returns error_block_id without closing socket
        ws.send_json(
            {
                "image": b64,
                "pipeline": [{"type": "nonexistent_operator", "block_id": "bad_blk", "params": {}}],
            }
        )
        r_bad_op = ws.receive_json()
        assert r_bad_op["success"] is False
        assert r_bad_op["error_block_id"] == "bad_blk"

        # 3. Malformed base64 returns error without closing socket
        ws.send_json({"image": "!!!not_base64!!!", "pipeline": []})
        r_bad_img = ws.receive_json()
        assert r_bad_img["success"] is False
        assert "Invalid frame data" in r_bad_img["error"]

        # 4. Subsequent valid frame still succeeds on the same connection
        ws.send_json({"image": b64, "pipeline": []})
        r_ok = ws.receive_json()
        assert r_ok["success"] is True
        assert r_ok["image"] is not None


def test_stream_executor_handles_bgra_to_jpeg_and_quality_clamping():
    bgra = np.full((16, 16, 4), 120, dtype=np.uint8)
    b64 = encode_image_base64(bgra, "png")
    req = StreamFrameRequest(image=b64, image_format="jpeg", quality=999, pipeline=[])
    assert req.quality == 95

    resp = execute_stream_frame(req)
    assert resp.success is True
    assert resp.image_format == "jpeg"
    decoded = decode_base64_image(resp.image)
    assert decoded.shape == (16, 16, 3)


def test_stream_executor_empty_and_oversized_frames():
    empty_req = StreamFrameRequest(image="   ", pipeline=[])
    r_empty = execute_stream_frame(empty_req)
    assert r_empty.success is False
    assert "Empty frame" in r_empty.error

    oversized_req = StreamFrameRequest(image="A" * (10 * 1024 * 1024 + 10), pipeline=[])
    r_big = execute_stream_frame(oversized_req)
    assert r_big.success is False
    assert "maximum allowed size" in r_big.error


def test_stream_executor_compile_cache_evicts_oldest_entry():
    b64 = _jpeg_b64(16, 16)
    cache: OrderedDict = OrderedDict()
    keys: list[tuple[str, int]] = []
    for i in range(10):
        graph = PipelineGraph(
            nodes=[{"id": f"n{i}", "type": "basic_readimage", "params": {}}],
            edges=[],
        )
        keys.append((graph.model_dump_json(), 3))
        resp = execute_stream_frame(StreamFrameRequest(image=b64, graph=graph), compile_cache=cache)
        assert resp.success is True
    assert len(cache) == 8
    assert keys[0] not in cache
    assert keys[1] not in cache
    for k in keys[2:]:
        assert k in cache


def test_stream_websocket_rejects_disallowed_origin(client):
    from starlette.websockets import WebSocketDisconnect

    try:
        with client.websocket_connect("/api/v1/pipeline/stream", headers={"Origin": "https://evil.example.com"}):
            raise AssertionError("Expected disallowed origin to be rejected")
    except WebSocketDisconnect as exc:
        assert exc.code == 1008


def test_stream_websocket_handles_binary_frame_without_crashing(client):
    b64 = _jpeg_b64(16, 16)
    with client.websocket_connect("/api/v1/pipeline/stream") as ws:
        ws.send_bytes(b"\x00\x01\x02")
        r_bin = ws.receive_json()
        assert r_bin["success"] is False
        assert "Binary WebSocket frames" in r_bin["error"]

        ws.send_json({"image": b64, "pipeline": []})
        r_ok = ws.receive_json()
        assert r_ok["success"] is True


def test_stream_websocket_does_not_leak_connection_counter_when_accept_fails(client, monkeypatch):
    async def failing_accept(self):
        raise RuntimeError("handshake aborted")

    monkeypatch.setattr(WebSocket, "accept", failing_accept)
    assert stream_module._active_connections == 0

    with (
        pytest.raises(Exception, match="handshake aborted"),
        client.websocket_connect("/api/v1/pipeline/stream"),
    ):
        pass

    assert stream_module._active_connections == 0

    # A subsequent healthy connection still works (no leaked slot against the cap).
    monkeypatch.undo()
    with client.websocket_connect("/api/v1/pipeline/stream") as ws:
        ws.send_json({"image": _jpeg_b64(16, 16), "pipeline": []})
        assert ws.receive_json()["success"] is True


def test_stream_executor_rejects_unsupported_format():
    b64 = _jpeg_b64(16, 16)
    resp = execute_stream_frame(StreamFrameRequest(image=b64, image_format="gif", pipeline=[]))
    assert resp.success is False
    assert "Unsupported image format" in resp.error


def test_stream_executor_handles_compile_db_error():
    from unittest.mock import patch

    b64 = _jpeg_b64(16, 16)
    graph = PipelineGraph(nodes=[{"id": "n1", "type": "basic_readimage", "params": {}}], edges=[])
    with patch("app.services.stream_executor.compile_graph", side_effect=RuntimeError("db down")):
        resp = execute_stream_frame(StreamFrameRequest(image=b64, graph=graph))
    assert resp.success is False
    assert resp.error == "Failed to compile pipeline graph."
    assert "db down" not in resp.error
