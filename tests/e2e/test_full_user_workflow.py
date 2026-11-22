"""
End-to-End User Workflow Test for Scriptify.

Simulates the complete user experience:
1. System diagnostic & health check.
2. Web UI template and asset loading.
3. Asynchronous job submission with image upload.
4. Polling job execution status until completion.
5. Verifying complete pipeline outputs, VKOS tripartite decisions, and provenance records.
"""

import io
import time
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from scriptify.api.app import app
from scriptify.core.config import settings
from scriptify.execution.local_cpu import LocalCPUBackend
from scriptify.jobs.manager import JobManager
from scriptify.models.schemas import JobStatusType, PipelineResult


@pytest.fixture(autouse=True)
def override_backend_to_cpu(monkeypatch):
    """Use LocalCPUBackend during E2E integration test so pipeline finishes asynchronously."""
    cpu_backend = LocalCPUBackend()
    import scriptify.api.routes as routes
    monkeypatch.setattr(routes, "job_manager", JobManager(backend=cpu_backend))


def test_full_creator_workflow():
    client = TestClient(app)

    # 1. Health & Backend Diagnostic
    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["status"] == "healthy"

    # 2. Web UI and Static Assets
    index_resp = client.get("/")
    assert index_resp.status_code == 200
    assert "Scriptify" in index_resp.text
    assert "vkosCard" in index_resp.text

    css_resp = client.get("/static/css/style.css")
    assert css_resp.status_code == 200

    js_resp = client.get("/static/js/app.js")
    assert js_resp.status_code == 200

    # 3. Creator uploads media and submits asynchronous pipeline job
    img = Image.new("RGB", (300, 300), color=(70, 130, 180))
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    img_bytes = buffer.getvalue()

    files = {"file": ("creator_sample.jpg", img_bytes, "image/jpeg")}
    form_data = {"style": "cinematic_overview", "force_fallback": "true"}

    submit_resp = client.post("/api/v1/jobs/submit", files=files, data=form_data)
    assert submit_resp.status_code == 202
    job_info = submit_resp.json()
    assert "job_id" in job_info
    job_id = job_info["job_id"]

    # 4. Client polls job status until complete
    max_wait = 300.0
    start = time.time()
    final_status = None

    while time.time() - start < max_wait:
        poll_resp = client.get(f"/api/v1/jobs/{job_id}/status")
        assert poll_resp.status_code == 200
        poll_data = poll_resp.json()
        if poll_data["status"] in [JobStatusType.COMPLETED.value, JobStatusType.FAILED.value]:
            final_status = poll_data
            break
        time.sleep(0.5)

    assert final_status is not None, f"Job timed out within {max_wait}s"
    assert final_status["status"] == JobStatusType.COMPLETED.value
    assert final_status["progress_pct"] == 100

    # 5. Client retrieves final pipeline results and inspects all contracts
    results_resp = client.get(f"/api/v1/jobs/{job_id}/results")
    assert results_resp.status_code == 200
    res_data = results_resp.json()

    pipeline_result = PipelineResult(**res_data)
    assert pipeline_result.sample_id == job_id
    assert pipeline_result.vkos_decision.decision in ["ENRICH", "SKIP", "UNKNOWN"]
    assert pipeline_result.vkos_decision.model_calibration_status == "UNCALIBRATED_PILOT_ESTIMATE"

    # Verify script output
    assert len(pipeline_result.script.narration_script) > 20
    assert pipeline_result.script.script_style == "cinematic_overview"

    # Verify provenance trace
    prov = pipeline_result.provenance
    assert prov.sample_id == job_id
    assert prov.pipeline_version == "0.1.0"
    assert prov.vkos_features is not None

    # Verify 13 CORE features
    vec = prov.vkos_features.to_feature_vector()
    assert len(vec) == 13
