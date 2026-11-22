"""
Asynchronous Job Manager for Scriptify.

Coordinates job submissions, background execution backend dispatching,
status tracking, and result retrieval.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import threading
from typing import Any, Dict, List, Optional, Set, Tuple

from scriptify.core.config import resolve_public_mode, settings
from scriptify.core.logging import get_logger
from scriptify.execution.base import ExecutionBackend
from scriptify.execution.kaggle import KaggleBackend
from scriptify.execution.local_cpu import LocalCPUBackend
from scriptify.execution.local_gpu import LocalGPUBackend
from scriptify.models.schemas import (
    JobStatusResponse,
    JobStatusType,
    PipelineResult,
)

logger = get_logger("jobs.manager")

_SAFE_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_ACTIVE_STATUSES = (JobStatusType.PENDING, JobStatusType.SUBMITTED, JobStatusType.RUNNING)


def _safe_child_path(base_dir: Path, filename: str) -> Path:
    """Resolve a child path strictly inside base_dir to prevent ../ traversal."""
    if not filename or "\x00" in filename or ".." in filename or "/" in filename or "\\" in filename:
        raise ValueError(f"Unsafe path component: {filename!r}")
    base_resolved = base_dir.resolve()
    candidate = (base_resolved / filename).resolve()
    if candidate == base_resolved or not candidate.is_relative_to(base_resolved):
        raise ValueError(f"Resolved path escapes base directory: {filename!r}")
    return candidate


class JobManager:
    """Thread-safe asynchronous job orchestrator."""

    def __init__(self, backend: Optional[ExecutionBackend] = None):
        self.jobs_dir = settings.data_dir / "jobs"
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir = settings.upload_dir
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._jobs: Dict[str, JobStatusResponse] = {}
        self._job_backends: Dict[str, str] = {}
        self._persisted_on_boot_ids: Set[str] = set()
        self._custom_backend = backend

        # Configure backends
        self.kaggle_backend = KaggleBackend()
        self.local_cpu_backend = LocalCPUBackend()
        self.local_gpu_backend = LocalGPUBackend()
        if backend is not None:
            self.backend = backend
        elif settings.backend in ("local_gpu", "gpu"):
            available, msg = self.local_gpu_backend.validate_availability()
            if available:
                self.backend = self.local_gpu_backend
                logger.info("Using LocalGPUBackend (CUDA acceleration)")
            else:
                self.backend = self.local_cpu_backend
                logger.warning(f"Local GPU requested but unavailable ({msg}). Falling back to LocalCPUBackend.")
        elif settings.backend == "local_cpu":
            self.backend = self.local_cpu_backend
            logger.info("Using LocalCPUBackend (testing mode)")
        else:
            self.backend = self.kaggle_backend
            logger.info("Using KaggleBackend (primary GPU execution)")


        # Load existing jobs from disk
        self._load_stored_jobs()

    def _load_stored_jobs(self):
        for job_file in self.jobs_dir.glob("*.json"):
            try:
                with open(job_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                b_name = data.pop("_backend", settings.backend)
                status = JobStatusResponse(**data)
                self._jobs[status.job_id] = status
                self._job_backends[status.job_id] = b_name
                self._persisted_on_boot_ids.add(status.job_id)
            except Exception as exc:
                logger.warning(f"Failed loading job record {job_file}: {exc}")

    def _save_job_record(self, status: JobStatusResponse):
        try:
            job_file = _safe_child_path(self.jobs_dir, f"{status.job_id}.json")
            data = status.model_dump(mode="json")
            data["_backend"] = self._job_backends.get(status.job_id, settings.backend)
            with open(job_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as exc:
            logger.error(f"Failed saving job record for {status.job_id}: {exc}")

    def count_active_jobs(self) -> int:
        """
        Count currently active (PENDING / SUBMITTED / RUNNING) jobs from this session,
        refreshing backend status so finished jobs release queue slots immediately.
        """
        with self._lock:
            candidates = [
                jid for jid, st in self._jobs.items()
                if st.status in _ACTIVE_STATUSES and jid not in self._persisted_on_boot_ids
            ]

        active_count = 0
        for jid in candidates:
            refreshed = self.get_status(jid)
            if refreshed is not None and refreshed.status in _ACTIVE_STATUSES:
                active_count += 1
        return active_count
    def _resolve_backend(self, backend_choice: Optional[str]) -> Tuple[str, ExecutionBackend]:
        if backend_choice:
            choice = backend_choice.lower()
            if self._custom_backend is not None:
                return (choice, self._custom_backend)
            if choice in ("local_cpu", "cpu"):
                return (choice, self.local_cpu_backend)
            elif choice in ("local_gpu", "gpu", "local"):
                available, msg = self.local_gpu_backend.validate_availability()
                if not available:
                    logger.warning(f"Local GPU requested but not available ({msg}). Gracefully falling back to Local CPU Engine.")
                    return ("local_cpu", self.local_cpu_backend)
                return (choice, self.local_gpu_backend)
            elif choice == "kaggle":
                return (choice, self.kaggle_backend)
            else:
                return (choice, self.backend)
        elif self._custom_backend is not None:
            choice = "kaggle" if isinstance(self._custom_backend, KaggleBackend) else ("local_cpu" if isinstance(self._custom_backend, LocalCPUBackend) else "local_gpu")
            return (choice, self._custom_backend)
        else:
            choice = settings.backend.lower()
            if choice in ("local_cpu", "cpu"):
                return (choice, self.local_cpu_backend)
            elif choice in ("local_gpu", "gpu", "local"):
                available, msg = self.local_gpu_backend.validate_availability()
                if not available:
                    logger.warning(f"Local GPU requested but not available ({msg}). Gracefully falling back to Local CPU Engine.")
                    return ("local_cpu", self.local_cpu_backend)
                return (choice, self.local_gpu_backend)
            elif choice == "kaggle":
                return (choice, self.kaggle_backend)
            else:
                return (choice, self.backend)

    def create_job(
        self,
        media_path: Path,
        options: Optional[Dict[str, Any]] = None,
    ) -> JobStatusResponse:
        """
        Register a new job and dispatch to configured execution backend.
        """
        options = options or {}
        job_id = f"job-{secrets.token_hex(12)}"
        backend_choice, target_backend = self._resolve_backend(options.get("backend"))
        self._job_backends[job_id] = backend_choice

        # Copy media into uploads under safe job-scoped filename
        safe_media_name = Path(media_path.name).name
        target_media = _safe_child_path(self.uploads_dir, f"{job_id}_{safe_media_name}")
        if media_path.resolve() != target_media.resolve():
            import shutil
            shutil.copy2(media_path, target_media)

        initial_status = JobStatusResponse(
            job_id=job_id,
            status=JobStatusType.SUBMITTED,
            stage="Dispatching to Backend",
            progress_pct=5,
            message=f"Job received and queued on {backend_choice} backend.",
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        with self._lock:
            self._jobs[job_id] = initial_status
            self._save_job_record(initial_status)

        # Dispatch execution
        try:
            available, reason = target_backend.validate_availability()
            if not available:
                logger.error(f"Execution backend unavailable: {reason}")
                initial_status.status = JobStatusType.EXECUTION_UNAVAILABLE
                initial_status.stage = "Backend Unavailable"
                initial_status.error = reason
                initial_status.message = f"{backend_choice} backend is currently unavailable: {reason}. No local GPU fallback allowed."
                with self._lock:
                    self._jobs[job_id] = initial_status
                    self._save_job_record(initial_status)
                return initial_status

            target_backend.submit_job(job_id, target_media, options)
            initial_status.stage = "Queued on Backend"
            initial_status.progress_pct = 15
            with self._lock:
                self._jobs[job_id] = initial_status
                self._save_job_record(initial_status)

        except Exception as exc:
            logger.error(f"Error submitting job {job_id}: {exc}", exc_info=True)
            initial_status.status = JobStatusType.FAILED
            initial_status.stage = "Submission Error"
            initial_status.error = "Job submission failed." if resolve_public_mode() else str(exc)
            with self._lock:
                self._jobs[job_id] = initial_status
                self._save_job_record(initial_status)

        return initial_status

    def get_status(self, job_id: str) -> Optional[JobStatusResponse]:
        """
        Query latest status of a job, checking the backend if in progress.
        """
        if not job_id or not _SAFE_JOB_ID_RE.fullmatch(job_id):
            return None
        with self._lock:
            cached = self._jobs.get(job_id)

        if cached is None:
            return None

        # If job is still in progress, query backend
        if cached.status in [JobStatusType.SUBMITTED, JobStatusType.RUNNING]:
            try:
                backend_choice = self._job_backends.get(job_id)
                _, target_backend = self._resolve_backend(backend_choice)
                backend_status = target_backend.check_status(job_id)
                with self._lock:
                    self._jobs[job_id] = backend_status
                    self._save_job_record(backend_status)
                return backend_status
            except Exception as exc:
                logger.error(f"Failed polling backend status for {job_id}: {exc}")

        return cached

    def get_result(self, job_id: str) -> Optional[PipelineResult]:
        """Retrieve the completed result for a job."""
        status = self.get_status(job_id)
        if status and status.result:
            return status.result

        # Try backend
        backend_choice = self._job_backends.get(job_id)
        _, target_backend = self._resolve_backend(backend_choice)
        result = target_backend.get_result(job_id)
        if result and status:
            status.result = result
            status.status = JobStatusType.COMPLETED
            with self._lock:
                self._jobs[job_id] = status
                self._save_job_record(status)
        return result


    def list_jobs(self) -> List[JobStatusResponse]:
        """Return all tracked jobs ordered by creation time descending."""
        with self._lock:
            all_jobs = list(self._jobs.values())
        all_jobs.sort(key=lambda j: j.created_at, reverse=True)
        return all_jobs
