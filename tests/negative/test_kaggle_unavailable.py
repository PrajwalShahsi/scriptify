"""
Negative Tests for Kaggle GPU Backend Availability and Invariant Verification.

Verifies:
1. When Kaggle credentials or API are unavailable, status is EXECUTION_UNAVAILABLE.
2. Invariant: There is NO silent local GPU fallback.
"""

from pathlib import Path
from unittest.mock import patch

from scriptify.core.config import settings
from scriptify.execution.kaggle import KaggleBackend
from scriptify.jobs.manager import JobManager
from scriptify.models.schemas import JobStatusType


def test_kaggle_backend_unavailable_when_unauthenticated(tmp_path):
    """Kaggle backend without credentials must fail explicitly."""
    backend = KaggleBackend(staging_root=tmp_path / "staging")

    with patch.object(backend, "_get_api", return_value=None):
        backend._unavailable_reason = "Credentials missing"
        available, reason = backend.validate_availability()

        assert not available
        assert "EXECUTION_UNAVAILABLE" in reason


def test_job_manager_reports_execution_unavailable(tmp_path):
    """JobManager must set EXECUTION_UNAVAILABLE and never fall back to local GPU."""
    dummy_media = tmp_path / "test_frame.jpg"
    dummy_media.write_bytes(b"\xFF\xD8\xFF\xE0" + b"\x00" * 100)

    kaggle_backend = KaggleBackend(staging_root=tmp_path / "staging")
    with patch.object(kaggle_backend, "validate_availability", return_value=(False, "Kaggle token missing")):
        manager = JobManager(backend=kaggle_backend)
        status_resp = manager.create_job(dummy_media, options={"style": "documentary_narration"})

        # Must be EXECUTION_UNAVAILABLE
        assert status_resp.status == JobStatusType.EXECUTION_UNAVAILABLE
        assert "Kaggle token missing" in status_resp.error
        assert "No local GPU fallback allowed" in status_resp.message
