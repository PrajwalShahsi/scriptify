"""
FastAPI Routes for Scriptify API and Frontend (Hardened Web Layer — Phase C-SEC).
"""

import os
from pathlib import Path
import secrets
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from scriptify.api.security import (
    ALLOWED_MEDIA_EXTENSIONS,
    JobSubmitOptions,
    get_client_ip,
    rate_limiter,
    resolve_rate_limit,
    safe_resolve_under,
    validate_job_id,
    validate_magic_bytes,
    validate_upload_extension,
    verify_access_token,
)
from scriptify.core.config import (
    resolve_access_token,
    resolve_max_queued_jobs,
    resolve_public_mode,
    settings,
)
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

# Cloudflare Free Quick Tunnel enforces a 100 MB request body limit
MAX_UPLOAD_MB: float = float(os.getenv("SCRIPTIFY_MAX_UPLOAD_MB", "100"))
_UPLOAD_CHUNK_BYTES: int = 1024 * 1024  # 1 MB streaming chunks


def get_max_upload_bytes() -> int:
    """Resolve effective maximum upload size in bytes from SCRIPTIFY_MAX_UPLOAD_MB or MAX_UPLOAD_MB."""
    raw = os.getenv("SCRIPTIFY_MAX_UPLOAD_MB")
    if raw is not None and raw.strip() != "":
        try:
            return int(float(raw.strip()) * 1024 * 1024)
        except ValueError:
            pass
    return int(float(MAX_UPLOAD_MB) * 1024 * 1024)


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
        "backend_status": "Operational" if (resolve_public_mode() and available) else reason,
    }


# ============================================================================
# 2. Asynchronous Job Submission & Management
# ============================================================================

@router.post("/api/v1/jobs/submit", response_model=JobStatusResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_job(
    request: Request,
    file: UploadFile = File(...),
    style: str = Form("documentary_narration"),
    force_fallback: bool = Form(False),
    max_objects: int = Form(5),
    backend: Optional[str] = Form(None),
):
    """
    Upload media and initiate an asynchronous processing pipeline job.
    Enforces optional access token, per-IP rate limiting, queue cap, extension allowlist,
    streaming size guard, real magic-byte verification, and CSPRNG server-generated filenames.
    """
    verify_access_token(request)

    client_ip = get_client_ip(request)
    submit_limit = resolve_rate_limit("SCRIPTIFY_RATE_LIMIT_SUBMIT_PER_MIN", 5)
    rate_limiter.check("submit", client_ip, max_requests=submit_limit, window_seconds=60)

    # Strictly validate allowed enum & range values before touching disk
    normalized_backend = backend.strip().lower() if isinstance(backend, str) and backend.strip() else None
    try:
        validated_options = JobSubmitOptions(
            style=style,
            force_fallback=force_fallback,
            max_objects=max_objects,
            backend=normalized_backend,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            detail="Invalid job submission parameters.",
        ) from exc

    # Enforce pending/running queue cap so remote clients cannot flood the GPU
    max_queued = resolve_max_queued_jobs()
    if job_manager.count_active_jobs() >= max_queued:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Server busy: maximum queued job capacity ({max_queued}) reached. Please retry shortly.",
        )

    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    ext = validate_upload_extension(file.filename)

    max_bytes = get_max_upload_bytes()
    max_mb = max_bytes / (1024 * 1024)
    http_413 = getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413)

    if getattr(file, "size", None) is not None and file.size > max_bytes:
        raise HTTPException(
            status_code=http_413,
            detail=(
                f"Uploaded file ({file.size / (1024 * 1024):.1f} MB) exceeds the "
                f"maximum allowed upload size of {max_mb:g} MB (Cloudflare tunnel limit)."
            ),
        )

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    # Ignore user-supplied filename completely: use CSPRNG UUID + allowlisted extension
    server_token = secrets.token_hex(12)
    server_filename = f"upload_{server_token}{ext}"
    part_filename = f".upload_{server_token}{ext}.part"
    stored_target = safe_resolve_under(settings.upload_dir, server_filename)
    temp_part = safe_resolve_under(settings.upload_dir, part_filename)

    total_bytes = 0
    header_buf = bytearray()
    try:
        with open(temp_part, "wb") as buffer:
            while True:
                chunk = file.file.read(_UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=http_413,
                        detail=(
                            f"Uploaded file exceeds the maximum allowed upload size of "
                            f"{max_mb:g} MB (Cloudflare tunnel limit)."
                        ),
                    )
                if len(header_buf) < 512:
                    need = 512 - len(header_buf)
                    header_buf.extend(chunk[:need])
                buffer.write(chunk)

        # Verify actual file magic bytes before committing upload
        validate_magic_bytes(bytes(header_buf), ext)
        temp_part.replace(stored_target)
    except HTTPException:
        if temp_part.exists():
            try:
                temp_part.unlink(missing_ok=True)
            except Exception:
                pass
        if stored_target.exists():
            try:
                stored_target.unlink(missing_ok=True)
            except Exception:
                pass
        raise
    except Exception:
        if temp_part.exists():
            try:
                temp_part.unlink(missing_ok=True)
            except Exception:
                pass
        if stored_target.exists():
            try:
                stored_target.unlink(missing_ok=True)
            except Exception:
                pass
        logger.exception("Failed to save uploaded file")
        raise HTTPException(status_code=500, detail="Internal server error")

    options = validated_options.model_dump()

    try:
        job_status = job_manager.create_job(stored_target, options)
    finally:
        # Remove temporary staging file once JobManager has copied it to its job-scoped file
        if stored_target.exists():
            try:
                stored_target.unlink(missing_ok=True)
            except Exception:
                pass
    return job_status


@router.get("/api/v1/jobs/{job_id}/status", response_model=JobStatusResponse)
async def get_job_status(job_id: str, request: Request):
    """Retrieve execution state, stage, progress, or errors for a job."""
    verify_access_token(request)
    client_ip = get_client_ip(request)
    poll_limit = resolve_rate_limit("SCRIPTIFY_RATE_LIMIT_POLL_PER_MIN", 60)
    rate_limiter.check("poll", client_ip, max_requests=poll_limit, window_seconds=60)

    safe_job_id = validate_job_id(job_id)
    status_resp = job_manager.get_status(safe_job_id)
    if status_resp is None:
        raise HTTPException(status_code=404, detail=f"Job '{safe_job_id}' not found")
    return status_resp


@router.get("/api/v1/jobs/{job_id}/results", response_model=PipelineResult)
async def get_job_results(job_id: str, request: Request):
    """Retrieve full pipeline artifacts, script, VKOS decision, and provenance."""
    verify_access_token(request)
    client_ip = get_client_ip(request)
    poll_limit = resolve_rate_limit("SCRIPTIFY_RATE_LIMIT_POLL_PER_MIN", 60)
    rate_limiter.check("poll", client_ip, max_requests=poll_limit, window_seconds=60)

    safe_job_id = validate_job_id(job_id)
    status_resp = job_manager.get_status(safe_job_id)
    if status_resp is None:
        raise HTTPException(status_code=404, detail=f"Job '{safe_job_id}' not found")

    if status_resp.status != JobStatusType.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Job '{safe_job_id}' is not complete (current status: {status_resp.status})",
        )

    result = job_manager.get_result(safe_job_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Result artifacts for job '{safe_job_id}' not found")

    return result


# ============================================================================
# 3. Media Serving & Frontend UI Routes
# ============================================================================

@router.get("/media/{filename:path}")
async def serve_media(filename: str, request: Request):
    """
    Serve allowlisted media files strictly inside upload_dir (disabled in public mode).
    Guards against ../ path traversal via safe_resolve_under() and extension allowlisting.
    """
    if resolve_public_mode():
        raise HTTPException(status_code=404, detail="Media endpoint disabled in public mode.")

    verify_access_token(request)
    media_path = safe_resolve_under(settings.upload_dir, filename)
    if media_path.suffix.lower() not in ALLOWED_MEDIA_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported media file type.")
    if not media_path.exists() or not media_path.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(media_path)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render the primary Scriptify creator web application."""
    available, reason = job_manager.backend.validate_availability()
    is_public = resolve_public_mode()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "backend": settings.backend,
            "backend_available": available,
            "backend_status": "Operational" if (is_public and available) else reason,
            "access_token_required": bool(resolve_access_token()),
            "public_mode": is_public,
        },
    )
