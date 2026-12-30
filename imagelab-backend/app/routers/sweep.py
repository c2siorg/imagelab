from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_db
from app.exceptions import AppException, PipelineExecutionError
from app.models.sweep import SweepRequest, SweepResponse
from app.services.sweep_executor import execute_sweep

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_db)]


@router.post("/v1/pipeline/sweep", response_model=SweepResponse)
def run_pipeline_sweep(request: SweepRequest, session: SessionDep):
    """Run a parameter sweep over 1-2 axes of a target pipeline block.

    Uses sync ``def`` so FastAPI runs CPU-bound OpenCV execution in its thread pool.
    """
    try:
        return execute_sweep(request, session=session)
    except AppException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except PipelineExecutionError as exc:
        raise HTTPException(status_code=400, detail=exc.user_friendly_message) from exc
