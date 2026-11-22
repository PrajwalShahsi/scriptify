"""
Integration tests for Scriptify FastAPI routes and job endpoints.
"""

import io
from fastapi.testclient import TestClient
import pytest
from PIL import Image

from scriptify.api.app import app
from scriptify.api.security import reset_rate_limiter
from scriptify.execution.local_cpu import LocalCPUBackend
from scriptify.jobs.manager import JobManager

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_api_rate_limiter():
    """Keep API integration tests isolated from per-IP rate-limit buckets."""
    reset_rate_limiter()
    yield
    reset_rate_limiter()


def test_health_endpoint():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "backend" in data
    assert "backend_available" in data


def test_submit_job_and_poll(tmp_path):
    # Create test image in memory
    img = Image.new("RGB", (200, 200), color=(100, 150, 200))
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format="JPEG")
    img_bytes = img_byte_arr.getvalue()

    files = {"file": ("sample_test.jpg", img_bytes, "image/jpeg")}
    data = {"style": "documentary_narration", "force_fallback": "true"}

    response = client.post("/api/v1/jobs/submit", files=files, data=data)
    assert response.status_code == 202
    job_info = response.json()
    assert "job_id" in job_info
    job_id = job_info["job_id"]

    # Poll status
    status_resp = client.get(f"/api/v1/jobs/{job_id}/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["job_id"] == job_id

    # Wait for background job thread to finish so it does not overlap with subsequent CPU tests
    import time
    deadline = time.time() + 120.0
    while time.time() < deadline:
        cur = client.get(f"/api/v1/jobs/{job_id}/status").json()
        if cur.get("status") in ("COMPLETED", "FAILED", "EXECUTION_UNAVAILABLE"):
            break
        time.sleep(1.0)


def test_invalid_job_status():
    response = client.get("/api/v1/jobs/non_existent_job_12345/status")
    assert response.status_code == 404


def test_oversized_upload_rejected_with_413(monkeypatch):
    """Uploads exceeding MAX_UPLOAD_MB / SCRIPTIFY_MAX_UPLOAD_MB must return HTTP 413 with JSON detail."""
    from datetime import datetime, timezone
    from unittest.mock import MagicMock
    import scriptify.api.routes as routes
    from scriptify.models.schemas import JobStatusResponse, JobStatusType

    monkeypatch.setenv("SCRIPTIFY_MAX_UPLOAD_MB", "1")
    fake_job = JobStatusResponse(
        job_id="job-under-limit-202",
        status=JobStatusType.SUBMITTED,
        stage="Job Initialized",
        progress_pct=10,
        created_at=datetime.now(timezone.utc).isoformat(),
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
    create_job_mock = MagicMock(return_value=fake_job)
    monkeypatch.setattr(routes.job_manager, "create_job", create_job_mock)

    # 1.5 MB payload exceeds the 1 MB test limit -> rejected with 413 before create_job
    oversized_bytes = b"x" * int(1.5 * 1024 * 1024)
    files = {"file": ("oversized_clip.mp4", oversized_bytes, "video/mp4")}
    data = {"style": "documentary_narration", "force_fallback": "true"}

    response = client.post("/api/v1/jobs/submit", files=files, data=data)
    assert response.status_code == 413
    body = response.json()
    assert "detail" in body
    assert "exceeds" in body["detail"].lower()
    assert "1 mb" in body["detail"].lower()
    create_job_mock.assert_not_called()

    # Normal upload under the limit passes the size guard and returns HTTP 202
    img = Image.new("RGB", (120, 120), color=(90, 120, 150))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    ok_files = {"file": ("under_limit.jpg", buf.getvalue(), "image/jpeg")}
    ok_resp = client.post("/api/v1/jobs/submit", files=ok_files, data=data)
    assert ok_resp.status_code == 202
    assert ok_resp.json()["job_id"] == "job-under-limit-202"
    create_job_mock.assert_called_once()
