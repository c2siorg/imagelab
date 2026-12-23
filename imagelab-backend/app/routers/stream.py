import logging
from collections import OrderedDict
from typing import Annotated

import anyio
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlmodel import Session

from app.database import get_db
from app.models.pipeline import PipelineStep
from app.models.stream import StreamFrameRequest, StreamFrameResponse
from app.services.stream_executor import MAX_STREAM_PAYLOAD_BYTES, execute_stream_frame

logger = logging.getLogger(__name__)

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]


@router.websocket("/v1/pipeline/stream")
async def stream_pipeline(websocket: WebSocket, session: SessionDep) -> None:
    """Real-time WebSocket endpoint for streaming video/webcam frames through a pipeline."""
    await websocket.accept()
    compile_cache: OrderedDict[tuple[str, int], list[PipelineStep]] = OrderedDict()

    try:
        while True:
            raw_text = await websocket.receive_text()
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

            # Run CPU-bound OpenCV frame processing off the asyncio event loop.
            response = await anyio.to_thread.run_sync(
                execute_stream_frame,
                frame_req,
                session,
                compile_cache,
            )
            await websocket.send_json(response.model_dump())
    except WebSocketDisconnect:
        logger.debug("Stream WebSocket client disconnected")
