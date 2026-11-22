"""
FastAPI Routes for Scriptify API and Frontend.
"""

import json
from pathlib import Path
import shutil
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates

from scriptify.core.config import settings
from scriptify.core.logging import get_logger
from scriptify.jobs.manager import JobManager
from scriptify.models.schemas import (
    JobStatusResponse,
    JobStatusType,
    PipelineResult,
)

logger = get_logger("api.routes")

router = APIRouter()
templates = Jinja2Templates(directory=str(settings.base_dir / "scriptify" / "web" / "templates"))
job_manager = JobManager()


# ============================================================================
# 1. Health & Backend Diagnostics
# ============================================================================

@router.get("/api/v1/health")
async def health_check():
    """Verify system health and execution backend readiness."""
    available, reason = job_manager.backend.validate_availability()
    return {
        "status": "healthy",
        "app_name": settings.app_name,
        "app_version": settings.app_version,
        "backend": settings.backend,
        "backend_available": available,
        "backend_status": reason,
    }


# ============================================================================
# 2. Asynchronous Job Submission & Management
# ============================================================================

@router.post("/api/v1/jobs/submit", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_job(
    file: UploadFile = File(...),
    style: str = Form("documentary_narration"),
    force_fallback: bool = Form(False),
    max_objects: int = Form(5),
    backend: Optional[str] = Form(None),
):
    """
    Upload media and initiate an asynchronous processing pipeline job.
    Dispatches to primary GPU backend (Kaggle) or CPU test backend.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")

    filename = Path(file.filename).name
    temp_target = settings.upload_dir / filename

    try:
        with open(temp_target, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as exc:
        logger.error(f"Failed to save uploaded file: {exc}")
        raise HTTPException(status_code=500, detail=f"File save error: {exc}")

    options = {
        "style": style,
        "force_fallback": force_fallback,
        "max_objects": max_objects,
        "backend": backend,
    }

    job_status = job_manager.create_job(temp_target, options)
    return job_status


@router.get("/api/v1/jobs/{job_id}/status", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """Retrieve execution state, stage, progress, or errors for a job."""
    status_resp = job_manager.get_status(job_id)
    if status_resp is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return status_resp


@router.get("/api/v1/jobs/{job_id}/results", response_model=PipelineResult)
async def get_job_results(job_id: str):
    """Retrieve full pipeline artifacts, script, VKOS decision, and provenance."""
    status_resp = job_manager.get_status(job_id)
    if status_resp is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    if status_resp.status != JobStatusType.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Job '{job_id}' is not complete (current status: {status_resp.status})",
        )

    result = job_manager.get_result(job_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Result artifacts for job '{job_id}' not found")

    return result


@router.get("/api/v1/jobs", response_model=List[JobStatusResponse])
async def list_jobs():
    """List all tracked processing jobs."""
    return job_manager.list_jobs()


# ============================================================================
# 3. Media Serving & Frontend UI Routes
# ============================================================================

@router.get("/media/{filename}")
async def serve_media(filename: str):
    """Serve uploaded media files for browser preview."""
    safe_name = Path(filename).name
    media_path = settings.upload_dir / safe_name
    if not media_path.exists():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(media_path)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render the primary Scriptify creator web application."""
    available, reason = job_manager.backend.validate_availability()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "backend": settings.backend,
            "backend_available": available,
            "backend_status": reason,
        },
    )
