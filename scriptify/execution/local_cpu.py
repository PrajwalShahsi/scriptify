"""
Local CPU Execution Backend.

Dedicated execution backend strictly for CPU testing, debugging, and offline unit runs.
NEVER uses local CUDA/GPU.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import threading
from typing import Any, Dict, Optional, Tuple

from scriptify.core.config import resolve_public_mode, settings
from scriptify.core.logging import get_logger
from scriptify.execution.base import ExecutionBackend
from scriptify.models.schemas import (
    JobStatusResponse,
    JobStatusType,
    PipelineResult,
)

logger = get_logger("execution.local_cpu")
_SAFE_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LocalCPUBackend(ExecutionBackend):
    """CPU-only execution backend for testing and local integration runs."""

    def __init__(self):
        self.jobs_state: Dict[str, JobStatusResponse] = {}
        self.results_dir = settings.results_dir
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def validate_availability(self) -> Tuple[bool, str]:
        """Local CPU is always available on host."""
        return (True, "Local CPU backend operational (strictly non-GPU).")

    def submit_job(
        self,
        job_id: str,
        media_path: Path,
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Submit job for synchronous or threaded CPU pipeline execution.
        """
        options = options or {}
        logger.info(
            f"Submitting CPU job: {job_id} for media: {media_path.name}",
            extra={"stage": "execution.local_cpu", "job_id": job_id},
        )

        with self._lock:
            self.jobs_state[job_id] = JobStatusResponse(
                job_id=job_id,
                status=JobStatusType.SUBMITTED,
                stage="Job Initialized",
                progress_pct=10,
                message="Submitted to local CPU backend.",
            )

        thread = threading.Thread(
            target=self._run_cpu_pipeline,
            args=(job_id, media_path, options),
            daemon=True,
        )
        thread.start()
        return job_id

    def _safe_result_file(self, job_id: str) -> Optional[Path]:
        if not job_id or not _SAFE_JOB_ID_RE.fullmatch(job_id):
            return None
        base = self.results_dir.resolve()
        candidate = (base / f"{job_id}_result.json").resolve()
        if not candidate.is_relative_to(base):
            return None
        return candidate

    def check_status(self, job_id: str) -> JobStatusResponse:
        with self._lock:
            if job_id in self.jobs_state:
                return self.jobs_state[job_id]

        # Check if saved to disk
        result_file = self._safe_result_file(job_id)
        if result_file is not None and result_file.exists():
            res = self.get_result(job_id)
            return JobStatusResponse(
                job_id=job_id,
                status=JobStatusType.COMPLETED,
                stage="Completed",
                progress_pct=100,
                result=res,
            )

        return JobStatusResponse(
            job_id=job_id,
            status=JobStatusType.FAILED,
            stage="Unknown",
            error=f"Job {job_id} not found in CPU backend.",
        )

    def get_result(self, job_id: str) -> Optional[PipelineResult]:
        result_file = self._safe_result_file(job_id)
        if result_file is None or not result_file.exists():
            return None
        try:
            with open(result_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return PipelineResult(**data)
        except Exception as exc:
            logger.error(f"Failed to read result file {result_file}: {exc}")
            return None

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            if job_id in self.jobs_state:
                self.jobs_state[job_id].status = JobStatusType.FAILED
                self.jobs_state[job_id].message = "Cancelled by user"
                return True
        return False

    def _run_cpu_pipeline(
        self,
        job_id: str,
        media_path: Path,
        options: Dict[str, Any],
    ) -> None:
        """Execute pipeline runner on CPU."""
        try:
            from scriptify.pipeline.runner import PipelineRunner

            runner = PipelineRunner(force_cpu=True)

            def update_progress(stage: str, pct: int):
                with self._lock:
                    if job_id in self.jobs_state:
                        self.jobs_state[job_id].stage = stage
                        self.jobs_state[job_id].progress_pct = pct
                        self.jobs_state[job_id].status = JobStatusType.RUNNING

            result = runner.run(
                media_path=media_path,
                sample_id=job_id,
                options=options,
                progress_callback=update_progress,
            )

            # Persist result
            result_file = self._safe_result_file(job_id)
            if result_file is None:
                raise ValueError("Invalid job identifier for result storage.")
            with open(result_file, "w", encoding="utf-8") as f:
                f.write(result.model_dump_json(indent=2))

            with self._lock:
                self.jobs_state[job_id] = JobStatusResponse(
                    job_id=job_id,
                    status=JobStatusType.COMPLETED,
                    stage="Completed",
                    progress_pct=100,
                    result=result,
                    completed_at=datetime.now(timezone.utc).isoformat(),
                    message="Pipeline finished successfully.",
                )

        except Exception as exc:
            logger.error(f"CPU Pipeline error on job {job_id}: {exc}", exc_info=True)
            with self._lock:
                self.jobs_state[job_id] = JobStatusResponse(
                    job_id=job_id,
                    status=JobStatusType.FAILED,
                    stage="Pipeline Failed",
                    progress_pct=100,
                    error="Pipeline execution failed." if resolve_public_mode() else str(exc),
                    message="Error during CPU pipeline execution.",
                )
