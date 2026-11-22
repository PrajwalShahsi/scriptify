"""
Local GPU Execution Backend.

Dedicated execution backend utilizing local NVIDIA GPU (e.g. RTX 3060 12GB VRAM)
for accelerated deep learning inference (Grounding DINO, OpenCLIP, Qwen2.5-VL).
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

logger = get_logger("execution.local_gpu")

# Module-level GPU execution lock so concurrent submissions serialize cleanly on one GPU
_GPU_EXECUTION_LOCK = threading.Lock()
_SAFE_JOB_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LocalGPUBackend(ExecutionBackend):
    """Local NVIDIA CUDA execution backend for interactive accelerated runs."""

    def __init__(self):
        self.jobs_state: Dict[str, JobStatusResponse] = {}
        self.results_dir = settings.results_dir
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def validate_availability(self) -> Tuple[bool, str]:
        """Verify local CUDA GPU availability and report device name and memory."""
        try:
            import torch
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                return (True, f"Local GPU operational: {gpu_name} ({vram_gb:.1f} GB VRAM).")
            return (False, "Local CUDA GPU not available (torch.cuda.is_available() is False).")
        except Exception as exc:
            return (False, f"Local GPU check failed: {exc}")

    def submit_job(
        self,
        job_id: str,
        media_path: Path,
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Submit job for threaded GPU pipeline execution."""
        options = options or {}
        logger.info(
            f"Submitting GPU job: {job_id} for media: {media_path.name}",
            extra={"stage": "execution.local_gpu", "job_id": job_id},
        )

        with self._lock:
            self.jobs_state[job_id] = JobStatusResponse(
                job_id=job_id,
                status=JobStatusType.SUBMITTED,
                stage="Job Initialized",
                progress_pct=10,
                message="Submitted to local GPU backend.",
            )

        thread = threading.Thread(
            target=self._run_gpu_pipeline,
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
            error=f"Job {job_id} not found in GPU backend.",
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

    def _run_gpu_pipeline(
        self,
        job_id: str,
        media_path: Path,
        options: Dict[str, Any],
    ) -> None:
        """Execute pipeline runner on GPU (or fallback to CPU if CUDA unavailable)."""
        try:
            from scriptify.pipeline.runner import PipelineRunner
            import torch

            has_cuda = False
            try:
                has_cuda = torch.cuda.is_available()
            except Exception:
                has_cuda = False

            if not has_cuda:
                logger.warning(f"Local GPU backend running job {job_id} on CPU because CUDA is unavailable.")

            def update_progress(stage: str, pct: int):
                with self._lock:
                    if job_id in self.jobs_state:
                        self.jobs_state[job_id].stage = stage
                        self.jobs_state[job_id].progress_pct = pct
                        self.jobs_state[job_id].status = JobStatusType.RUNNING

            if _GPU_EXECUTION_LOCK.locked():
                with self._lock:
                    if job_id in self.jobs_state:
                        self.jobs_state[job_id].stage = "Queued for GPU Execution"
                        self.jobs_state[job_id].progress_pct = 12
                        self.jobs_state[job_id].message = "Waiting for active GPU job to finish."

            with _GPU_EXECUTION_LOCK:
                runner = PipelineRunner(force_cpu=not has_cuda)
                result = runner.run(
                    media_path=media_path,
                    sample_id=job_id,
                    options=options,
                    progress_callback=update_progress,
                )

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
                    message="GPU pipeline finished successfully.",
                )

        except Exception as exc:
            logger.error(f"GPU Pipeline error on job {job_id}: {exc}", exc_info=True)
            with self._lock:
                self.jobs_state[job_id] = JobStatusResponse(
                    job_id=job_id,
                    status=JobStatusType.FAILED,
                    stage="Pipeline Failed",
                    progress_pct=100,
                    error="Pipeline execution failed." if resolve_public_mode() else str(exc),
                    message="Error during GPU pipeline execution.",
                )
