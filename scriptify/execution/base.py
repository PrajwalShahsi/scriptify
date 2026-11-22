"""
ExecutionBackend Abstract Base Class.

Defines the contract for executing the Scriptify pipeline either remotely on
Kaggle (the primary GPU execution backend) or locally via CPU testing.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from scriptify.models.schemas import JobStatusResponse, PipelineResult


class ExecutionBackend(ABC):
    """Abstract interface for all Scriptify execution backends."""

    @abstractmethod
    def validate_availability(self) -> Tuple[bool, str]:
        """
        Verify backend readiness, connectivity, and authentication.

        Returns:
            Tuple[bool, str]: (is_available, status_message)
        """
        pass

    @abstractmethod
    def submit_job(
        self,
        job_id: str,
        media_path: Path,
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Submit a media sample for pipeline execution.

        Args:
            job_id: Unique identifier for this processing job.
            media_path: Local path to the uploaded image or video.
            options: Optional runtime parameters (e.g. style, max_objects).

        Returns:
            str: Backend execution tracking ID (e.g. Kaggle kernel slug or local task ID).
        """
        pass

    @abstractmethod
    def check_status(self, job_id: str) -> JobStatusResponse:
        """
        Poll current execution status of a submitted job.

        Args:
            job_id: Unique identifier for this processing job.

        Returns:
            JobStatusResponse: Pydantic model with status, stage, progress, and errors.
        """
        pass

    @abstractmethod
    def get_result(self, job_id: str) -> Optional[PipelineResult]:
        """
        Retrieve completed pipeline results and artifacts.

        Args:
            job_id: Unique identifier for this processing job.

        Returns:
            Optional[PipelineResult]: Pipeline output schema or None if incomplete/failed.
        """
        pass

    @abstractmethod
    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel an in-progress or queued execution job.

        Args:
            job_id: Unique identifier for this processing job.

        Returns:
            bool: True if cancellation was acknowledged.
        """
        pass
