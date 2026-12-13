import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.database import get_db
from app.exceptions import PipelineExecutionError
from app.models.pipeline import (
    ExportPythonRequest,
    ExportPythonResponse,
    PipelineRequest,
    PipelineResponse,
    PipelineTimings,
    StepInspectResponse,
)
from app.services.execution_history import record_pipeline_execution
from app.services.graph_engine import compile_graph
from app.services.pipeline_executor import execute_pipeline, inspect_step
from app.services.python_exporter import (
    export_graph_to_python,
    export_pipeline_to_python,
    slugify_filename,
)
from app.services.python_exporter.notebook import build_notebook_json
from app.utils.image import decode_base64_image

logger = logging.getLogger(__name__)

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.post("/v1/pipeline/executions", response_model=PipelineResponse)
def create_execution(request: PipelineRequest, session: SessionDep):
    """Execute an image processing pipeline.

    This endpoint performs CPU-bound OpenCV processing (image decoding,
    operator execution, and re-encoding). It intentionally uses ``def``
    instead of ``async def`` so that FastAPI runs it in a threadpool,
    preventing the asyncio event loop from being blocked.

    See: https://fastapi.tiangolo.com/async/
    """
    try:
        if request.graph is not None:
            image = decode_base64_image(request.image)
            input_channels = 1 if image.ndim == 2 else image.shape[2]
            request.pipeline = compile_graph(request.graph, session, input_channels)
        response = execute_pipeline(request)
    except PipelineExecutionError as e:
        logger.error(f"Pipeline execution error: {e}")
        history_response = PipelineResponse(
            success=False,
            execution_id=e.execution_id,
            error=e.user_friendly_message,
            step=e.step,
            error_block_id=e.step_id,
            timings=PipelineTimings(total_ms=0, steps=[]),
            step_results=e.step_results,
        )
        record_pipeline_execution(session, request, history_response)
        return JSONResponse(
            status_code=200,
            content={
                "success": False,
                "execution_id": e.execution_id,
                "error": e.user_friendly_message,
                "step": e.step,
                "error_block_id": e.step_id,
                "timings": {"total_ms": 0, "steps": []},
                "step_results": [result.model_dump() for result in e.step_results],
            },
        )
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "execution_id": "",
                "error": str(e),
                "step": 0,
                "timings": {"total_ms": 0, "steps": []},
                "step_results": [],
            },
        )
    except Exception:
        logger.exception("Unexpected error during pipeline execution")
        raise HTTPException(status_code=500, detail="Internal pipeline error") from None

    record_pipeline_execution(session, request, response)
    if not response.success:
        return JSONResponse(
            status_code=200,
            content=response.model_dump(),
        )
    return response


@router.get("/v1/pipeline/executions/{execution_id}/steps/inspect", response_model=StepInspectResponse)
def inspect_execution_step(execution_id: str, block_id: str):
    """Return the full-resolution image and analysis for a cached step."""
    result = inspect_step(execution_id, block_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Step result not found or expired")
    return StepInspectResponse(success=True, **result)


@router.post("/v1/pipeline/export-python", response_model=ExportPythonResponse)
def export_python_pipeline(request: ExportPythonRequest, session: SessionDep):
    """Export a pipeline or graph as a runnable Python OpenCV script."""
    try:
        if request.graph is not None:
            code, unsupported = export_graph_to_python(
                graph=request.graph,
                session=session,
                pipeline_name=request.pipeline_name,
                input_default=request.input_filename,
                output_default=request.output_filename,
            )
        else:
            code, unsupported = export_pipeline_to_python(
                steps=request.pipeline or [],
                pipeline_name=request.pipeline_name,
                input_default=request.input_filename,
                output_default=request.output_filename,
            )

        filename = slugify_filename(request.pipeline_name)
        return ExportPythonResponse(
            success=True,
            code=code,
            filename=filename,
            unsupported_operators=unsupported,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Failed to export pipeline to Python")
        raise HTTPException(status_code=500, detail="Failed to export pipeline to Python script.") from e


@router.post("/v1/pipeline/export-notebook", response_model=ExportPythonResponse)
def export_notebook_pipeline(request: ExportPythonRequest, session: SessionDep):
    """Export a pipeline or graph as a runnable Jupyter Notebook (.ipynb)."""
    try:
        if request.graph is not None:
            code, unsupported = export_graph_to_python(
                graph=request.graph,
                session=session,
                pipeline_name=request.pipeline_name,
                input_default=request.input_filename,
                output_default=request.output_filename,
            )
        else:
            code, unsupported = export_pipeline_to_python(
                steps=request.pipeline or [],
                pipeline_name=request.pipeline_name,
                input_default=request.input_filename,
                output_default=request.output_filename,
            )

        py_filename = slugify_filename(request.pipeline_name)
        ipynb_filename = py_filename[:-3] + ".ipynb" if py_filename.endswith(".py") else f"{py_filename}.ipynb"
        notebook_json = build_notebook_json(
            code=code,
            pipeline_name=request.pipeline_name,
            input_filename=request.input_filename,
            output_filename=request.output_filename,
        )
        return ExportPythonResponse(
            success=True,
            code=notebook_json,
            filename=ipynb_filename,
            unsupported_operators=unsupported,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        logger.exception("Failed to export pipeline to Jupyter Notebook")
        raise HTTPException(status_code=500, detail="Failed to export pipeline to Jupyter Notebook.") from e
