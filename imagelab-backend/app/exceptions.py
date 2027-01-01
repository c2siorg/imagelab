import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Base application exception with HTTP status code and message."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class PipelineExecutionError(Exception):
    """Structured error for pipeline step execution failures."""

    def __init__(
        self,
        step_id: str,
        step_type: str,
        user_friendly_message: str,
        step: int | None = None,
        execution_id: str = "",
        step_results: list | None = None,
    ):
        self.step_id = step_id
        self.step_type = step_type
        self.user_friendly_message = user_friendly_message
        self.step = step
        self.execution_id = execution_id
        self.step_results = step_results or []
        super().__init__(user_friendly_message)


class MacroDepthLimitExceeded(AppException, ValueError):
    """Raised when macro expansion depth exceeds maximum allowed limit (10)."""

    def __init__(self, message: str = "Macro expansion depth limit exceeded (> 10)"):
        super().__init__(message=message, status_code=400)


class MemoryLimitExceededException(AppException, ValueError):
    """Raised when image processing memory usage exceeds configured threshold."""

    def __init__(self, message: str = "Memory limit exceeded during image processing"):
        super().__init__(message=message, status_code=400)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "message": exc.message, "data": None},
    )


def _cors_headers_for_request(request: Request) -> dict[str, str]:
    origin = request.headers.get("origin")
    if not origin:
        return {}
    allowed_origins = get_settings().cors_origins
    if origin in allowed_origins:
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    if "*" in allowed_origins:
        return {"Access-Control-Allow-Origin": "*"}
    return {}


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error(f"Global exception caught: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal Server Error",
            "step": None,
            "image": None,
            "image_format": None,
            "timings": None,
        },
        headers=_cors_headers_for_request(request),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register all custom exception handlers on the FastAPI app."""
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(Exception, global_exception_handler)
