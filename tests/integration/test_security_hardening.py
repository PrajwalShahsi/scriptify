"""
Automated Security Hardening Tests for Scriptify Web Layer (Phase C-SEC).

Verifies:
1. Path traversal defenses (../, URL-encoded, backslash, .env) on /media and /jobs endpoints.
2. Upload extension allowlist, real magic-byte verification, and CSPRNG server-generated filenames.
3. Streaming upload size cap -> HTTP 413.
4. Per-IP sliding-window rate limiting -> HTTP 429 + Retry-After, plus loopback-only CF-Connecting-IP.
5. Max active/queued job cap -> HTTP 503.
6. Strict enum/range schema validation -> HTTP 422.
7. Security headers (X-Content-Type-Options, X-Frame-Options, CSP, Referrer-Policy, Permissions-Policy)
   and non-wildcard CORS policy.
8. Optional SCRIPTIFY_ACCESS_TOKEN gate (401 on missing/wrong token, 202 on valid token, conditional UI input).
9. Public mode lockdown (/docs, /redoc, /openapi.json disabled; generic 500 error with zero path/traceback leaks).
10. Zero innerHTML XSS sinks in scriptify/web/static/js/app.js.
"""

from datetime import datetime, timezone
import io
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from scriptify.api.app import app, create_app
import scriptify.api.routes as routes
from scriptify.api.security import get_client_ip, reset_rate_limiter
from scriptify.models.schemas import JobStatusResponse, JobStatusType


@pytest.fixture(autouse=True)
def clean_rate_limiter_fixture():
    """Ensure rate-limit state never bleeds into or out of security tests."""
    reset_rate_limiter()
    yield
    reset_rate_limiter()


def _make_valid_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (64, 64), color=(120, 140, 160))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_fake_job(job_id: str = "job-0123456789abcdef01234567") -> JobStatusResponse:
    now = datetime.now(timezone.utc).isoformat()
    return JobStatusResponse(
        job_id=job_id,
        status=JobStatusType.SUBMITTED,
        stage="Job Initialized",
        progress_pct=10,
        created_at=now,
        updated_at=now,
    )


def test_path_traversal_and_public_job_listing_blocked():
    """Path traversal attempts (../../.env) and unauthenticated job listing must be blocked."""
    client = TestClient(app)

    traversal_urls = [
        "/media/../../.env",
        "/media/..%2F..%2F.env",
        "/media/..%5C..%5C.env",
        "/media/.env",
        "/api/v1/jobs/..%2F..%2F.env/status",
        "/api/v1/jobs/..%2F..%2F.env/results",
        "/api/v1/jobs/..%5C.env/status",
    ]
    for url in traversal_urls:
        resp = client.get(url)
        assert resp.status_code in (400, 404), f"Expected 400/404 for {url}, got {resp.status_code}"
        assert "SCRIPTIFY_QWEN_CACHE_DIR" not in resp.text

    # Global multi-user job listing endpoint must not be publicly exposed
    list_resp = client.get("/api/v1/jobs")
    assert list_resp.status_code == 404


def test_spoofed_html_jpg_and_disallowed_extensions_rejected(monkeypatch):
    """Fake .jpg containing <script> HTML bytes or disallowed extensions must be rejected (415)."""
    client = TestClient(app)
    create_mock = MagicMock(return_value=_make_fake_job())
    monkeypatch.setattr(routes.job_manager, "create_job", create_mock)
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)

    # 1. Fake .jpg with HTML/JS payload
    resp_script = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("avatar.jpg", b"<script>alert(1)</script>", "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp_script.status_code in (400, 415)
    create_mock.assert_not_called()

    # 2. Fake .png with SVG/XML payload
    resp_svg = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("diagram.png", b'<?xml version="1.0"?><svg onload="alert(1)"/>', "image/png")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp_svg.status_code in (400, 415)
    create_mock.assert_not_called()

    # 3. Disallowed .html extension
    resp_html = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("evil.html", b"<html><body>xss</body></html>", "text/html")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp_html.status_code in (400, 415)
    create_mock.assert_not_called()

    # 4. Windows PE executable disguised as .mp4
    resp_exe = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("clip.mp4", b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00", "video/mp4")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp_exe.status_code in (400, 415)
    create_mock.assert_not_called()


def test_server_generated_uuid_filename_ignores_user_filename(monkeypatch):
    """Uploads must be stored under CSPRNG server-generated names, ignoring user traversal names."""
    client = TestClient(app)
    captured_paths = []

    def fake_create_job(media_path: Path, options: dict):
        captured_paths.append(media_path.name)
        return _make_fake_job()

    monkeypatch.setattr(routes.job_manager, "create_job", fake_create_job)
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)

    resp = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("../../evil<script>.jpg", _make_valid_jpeg_bytes(), "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp.status_code == 202
    assert len(captured_paths) == 1
    stored_name = captured_paths[0]
    assert re.fullmatch(r"upload_[0-9a-f]{24}\.jpg", stored_name), f"Unexpected stored filename: {stored_name}"
    assert "evil" not in stored_name
    assert "script" not in stored_name


def test_oversized_upload_returns_413(monkeypatch):
    """Uploads exceeding SCRIPTIFY_MAX_UPLOAD_MB must fail with HTTP 413."""
    client = TestClient(app)
    monkeypatch.setenv("SCRIPTIFY_MAX_UPLOAD_MB", "1")
    create_mock = MagicMock(return_value=_make_fake_job())
    monkeypatch.setattr(routes.job_manager, "create_job", create_mock)
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)

    payload = b"\xff\xd8\xff\xe0" + (b"0" * int(1.25 * 1024 * 1024))
    resp = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("too_big.jpg", payload, "image/jpeg")},
        data={"style": "documentary_narration", "force_fallback": "true"},
    )
    assert resp.status_code == 413
    assert "exceeds" in resp.json()["detail"].lower()
    create_mock.assert_not_called()


def test_rate_limit_exceeded_returns_429_and_cf_ip_loopback_only(monkeypatch):
    """Exceeding per-IP /submit limit must return HTTP 429 with Retry-After; CF-Connecting-IP only trusted from loopback."""
    client = TestClient(app)
    monkeypatch.setenv("SCRIPTIFY_RATE_LIMIT_SUBMIT_PER_MIN", "3")
    monkeypatch.setattr(routes.job_manager, "create_job", MagicMock(return_value=_make_fake_job()))
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)

    jpeg_bytes = _make_valid_jpeg_bytes()
    for i in range(3):
        r = client.post(
            "/api/v1/jobs/submit",
            files={"file": (f"ok_{i}.jpg", jpeg_bytes, "image/jpeg")},
            data={"style": "instagram_reel", "force_fallback": "true"},
        )
        assert r.status_code == 202

    blocked = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("blocked.jpg", jpeg_bytes, "image/jpeg")},
        data={"style": "instagram_reel", "force_fallback": "true"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers

    # Unit check on loopback-only CF-Connecting-IP extraction
    req_loopback = SimpleNamespace(
        client=SimpleNamespace(host="127.0.0.1"),
        headers={"CF-Connecting-IP": "203.0.113.42"},
    )
    assert get_client_ip(req_loopback) == "203.0.113.42"

    req_remote_spoof = SimpleNamespace(
        client=SimpleNamespace(host="198.51.100.7"),
        headers={"CF-Connecting-IP": "203.0.113.42"},
    )
    assert get_client_ip(req_remote_spoof) == "198.51.100.7"


def test_queue_cap_returns_503_and_invalid_schema_returns_422(monkeypatch):
    """Pending/active queue cap must return HTTP 503; invalid enum/range params must return 422."""
    client = TestClient(app)
    monkeypatch.setenv("SCRIPTIFY_MAX_QUEUED_JOBS", "2")
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 2)

    resp_busy = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("queued.jpg", _make_valid_jpeg_bytes(), "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert resp_busy.status_code == 503

    # Invalid style enum rejected with 422 before queue/file save
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)
    resp_bad_style = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("valid.jpg", _make_valid_jpeg_bytes(), "image/jpeg")},
        data={"style": "not_a_real_style", "force_fallback": "true"},
    )
    assert resp_bad_style.status_code == 422

    # Invalid backend rejected with 422
    resp_bad_backend = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("valid.jpg", _make_valid_jpeg_bytes(), "image/jpeg")},
        data={"style": "youtube_creator", "backend": "shell_inject", "force_fallback": "true"},
    )
    assert resp_bad_backend.status_code == 422


def test_security_headers_and_cors_policy():
    """Security headers must be present on all responses and CORS must never allow wildcard + credentials."""
    client = TestClient(app)

    for path in ("/", "/api/v1/health", "/static/js/app.js"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Referrer-Policy") == "no-referrer"
        assert "camera=()" in resp.headers.get("Permissions-Policy", "")
        csp = resp.headers.get("Content-Security-Policy", "")
        assert "script-src 'self'" in csp
        assert "object-src 'none'" in csp
        assert "frame-ancestors 'none'" in csp

    # Untrusted cross-origin preflight must NOT be granted credentials or wildcard echo
    cors_resp = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors_resp.headers.get("Access-Control-Allow-Origin") != "https://evil.example.com"
    assert cors_resp.headers.get("Access-Control-Allow-Credentials") != "true"


def test_optional_access_token_gate(monkeypatch):
    """SCRIPTIFY_ACCESS_TOKEN must reject missing/wrong tokens with 401 and accept valid tokens."""
    client = TestClient(app)
    monkeypatch.setattr(routes.job_manager, "create_job", MagicMock(return_value=_make_fake_job()))
    monkeypatch.setattr(routes.job_manager, "count_active_jobs", lambda: 0)

    # Without token configured: UI hides token box and submit works without header
    monkeypatch.delenv("SCRIPTIFY_ACCESS_TOKEN", raising=False)
    html_no_tok = client.get("/").text
    assert 'id="accessTokenInput"' not in html_no_tok

    # With token configured: UI renders token box, missing/wrong header -> 401, valid -> 202
    monkeypatch.setenv("SCRIPTIFY_ACCESS_TOKEN", "super-secret-demo-token-42")
    html_with_tok = client.get("/").text
    assert 'id="accessTokenInput"' in html_with_tok

    jpeg_bytes = _make_valid_jpeg_bytes()
    r_missing = client.post(
        "/api/v1/jobs/submit",
        files={"file": ("a.jpg", jpeg_bytes, "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert r_missing.status_code == 401

    r_wrong = client.post(
        "/api/v1/jobs/submit",
        headers={"X-Access-Token": "wrong-token"},
        files={"file": ("a.jpg", jpeg_bytes, "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert r_wrong.status_code == 401

    r_status_unauth = client.get("/api/v1/jobs/job-0123456789abcdef01234567/status")
    assert r_status_unauth.status_code == 401

    r_valid = client.post(
        "/api/v1/jobs/submit",
        headers={"X-Access-Token": "super-secret-demo-token-42"},
        files={"file": ("a.jpg", jpeg_bytes, "image/jpeg")},
        data={"style": "youtube_creator", "force_fallback": "true"},
    )
    assert r_valid.status_code == 202


def test_public_mode_disables_docs_and_500_hides_paths(monkeypatch):
    """SCRIPTIFY_PUBLIC_MODE=true disables /docs, /redoc, /openapi.json, /media and hides internal 500 tracebacks."""
    monkeypatch.setenv("SCRIPTIFY_PUBLIC_MODE", "true")
    public_app = create_app(public_mode=True)

    @public_app.get("/api/v1/_test_internal_crash")
    async def _crash_route():
        raise RuntimeError(r"Secret internal crash at D:\My Drive\Scriptify\secret.py line 99")

    client = TestClient(public_app, raise_server_exceptions=False)

    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/media/anything.jpg").status_code == 404

    crash_resp = client.get("/api/v1/_test_internal_crash")
    assert crash_resp.status_code == 500
    assert crash_resp.json() == {"detail": "Internal server error"}
    assert "D:\\" not in crash_resp.text
    assert "Traceback" not in crash_resp.text
    assert "secret.py" not in crash_resp.text
    assert crash_resp.headers.get("X-Content-Type-Options") == "nosniff"


def test_frontend_app_js_has_no_innerhtml_xss_sinks():
    """scriptify/web/static/js/app.js must not use innerHTML anywhere."""
    app_js = Path("scriptify/web/static/js/app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in app_js
    assert "outerHTML" not in app_js
    assert "document.write(" not in app_js
