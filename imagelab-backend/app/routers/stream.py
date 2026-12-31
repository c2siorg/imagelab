import logging
from collections import OrderedDict

import anyio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.config import get_settings
from app.database import get_db
from app.models.pipeline import PipelineStep
from app.models.stream import StreamFrameRequest, StreamFrameResponse
from app.services.stream_executor import MAX_STREAM_PAYLOAD_BYTES, execute_stream_frame

logger = logging.getLogger(__name__)

router = APIRouter()
MAX_STREAM_CONNECTIONS = 16
_STREAM_THREAD_LIMITER = anyio.CapacityLimiter(8)
_active_connections = 0


def _is_origin_allowed(origin: str | None) -> bool:
    """Validate WebSocket Origin against configured CORS origins when provided."""
    if origin is None:
        return True
    allowed_origins = get_settings().cors_origins
    return "*" in allowed_origins or origin in allowed_origins


@router.websocket("/v1/pipeline/stream")
async def stream_pipeline(websocket: WebSocket) -> None:
    """Real-time WebSocket endpoint for streaming video/webcam frames through a pipeline."""
    global _active_connections
    if not _is_origin_allowed(websocket.headers.get("origin")):
        await websocket.close(code=1008)
        return
    if _active_connections >= MAX_STREAM_CONNECTIONS:
        await websocket.close(code=1013)
        return

    # Reserve the slot only after the handshake succeeds: a failed accept()
    # must not leak a connection against MAX_STREAM_CONNECTIONS.
    await websocket.accept()
    try:
        _active_connections += 1
        compile_cache: OrderedDict[tuple[str, int], list[PipelineStep]] = OrderedDict()
        session_factory = websocket.app.dependency_overrides.get(get_db, get_db)

        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            raw_text = message.get("text")
            if raw_text is None:
                err_resp = StreamFrameResponse(
                    success=False,
                    error="Binary WebSocket frames are not supported; send JSON text.",
                )
                await websocket.send_json(err_resp.model_dump())
                continue

            if len(raw_text) > MAX_STREAM_PAYLOAD_BYTES:
                err_resp = StreamFrameResponse(
                    success=False,
                    error="WebSocket message exceeds maximum frame size.",
                )
                await websocket.send_json(err_resp.model_dump())
                continue

            try:
                frame_req = StreamFrameRequest.model_validate_json(raw_text)
            except (ValidationError, ValueError) as exc:
                err_resp = StreamFrameResponse(
                    success=False,
                    error=f"Invalid stream frame payload: {exc}",
                )
                await websocket.send_json(err_resp.model_dump())
                continue

            # Run CPU-bound OpenCV frame processing off the asyncio event loop
            # with a dedicated limiter so stream load does not starve REST routes.
            response = await anyio.to_thread.run_sync(
                execute_stream_frame,
                frame_req,
                None,
                compile_cache,
                session_factory,
                limiter=_STREAM_THREAD_LIMITER,
            )
            await websocket.send_json(response.model_dump())
    except WebSocketDisconnect:
        logger.debug("Stream WebSocket client disconnected")
    finally:
        _active_connections -= 1
