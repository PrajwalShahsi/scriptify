"""
Integration tests for Scriptify FastAPI routes and job endpoints.
"""

import io
from fastapi.testclient import TestClient
import pytest
from PIL import Image

from scriptify.api.app import app
from scriptify.execution.local_cpu import LocalCPUBackend
from scriptify.jobs.manager import JobManager

client = TestClient(app)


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


def test_invalid_job_status():
    response = client.get("/api/v1/jobs/non_existent_job_12345/status")
    assert response.status_code == 404
