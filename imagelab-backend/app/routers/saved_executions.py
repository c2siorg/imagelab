"""Execute a saved, versioned pipeline against an uploaded image."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_db
from app.models.persistence import Pipeline, PipelineVersion
from app.models.pipeline import PipelineRequest, PipelineResponse
from app.routers.pipeline import create_execution
from app.services.graph_engine import coerce_saved_pipeline_graph

router = APIRouter(prefix="/v1/pipelines", tags=["pipelines"])
SessionDep = Annotated[Session, Depends(get_db)]


class SavedPipelineExecutionRequest(BaseModel):
    image: str
    image_format: str = "png"


@router.post("/{pipeline_id}/executions", response_model=PipelineResponse)
def execute_saved_pipeline(
    pipeline_id: uuid.UUID,
    request: SavedPipelineExecutionRequest,
    session: SessionDep,
    version_number: Annotated[int | None, Query(ge=1)] = None,
):
    """Execute the latest or a selected saved version of a pipeline.

    The image is processed through the same compilation and execution path as
    ``POST /api/v1/pipeline/executions``. Only regular pipelines are executable;
    macro records are rejected.
    """
    pipeline = session.get(Pipeline, pipeline_id)
    if pipeline is None or pipeline.is_macro:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    query = select(PipelineVersion).where(PipelineVersion.pipeline_id == pipeline_id)
    if version_number is not None:
        query = query.where(PipelineVersion.version_number == version_number)
    version = session.exec(query.order_by(PipelineVersion.version_number.desc()).limit(1)).first()
    if version is None:
        detail = (
            f"Version {version_number} not found for this pipeline"
            if version_number is not None
            else "No versions found for this pipeline"
        )
        raise HTTPException(status_code=404, detail=detail)

    try:
        graph = coerce_saved_pipeline_graph(version.pipeline_json)
    except (TypeError, ValueError) as exc:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "execution_id": "",
                "error": f"Invalid saved pipeline: {exc}",
                "step": 0,
                "timings": {"total_ms": 0, "steps": []},
                "step_results": [],
            },
        )

    pipeline_request = PipelineRequest(
        image=request.image,
        image_format=request.image_format,
        graph=graph,
    )
    return create_execution(pipeline_request, session)
