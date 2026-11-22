"""
Web-Layer Security Primitives for Scriptify (Phase C-SEC).

Provides:
- Strict media upload extension allowlist & real magic-byte validation
- Path-traversal containment (.resolve().is_relative_to) & strict job_id validation
- Strict Pydantic request-parameter schema validation (extra="forbid")
- Optional SCRIPTIFY_ACCESS_TOKEN constant-time verification (hmac.compare_digest)
- Thread-safe per-IP sliding-window rate limiter with loopback-only CF-Connecting-IP support
"""

from collections import deque
import hmac
import ipaddress
import os
from pathlib import Path
import re
import threading
import time
from typing import Deque, Dict, Literal, Optional, Tuple

from fastapi import HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from scriptify.core.config import resolve_access_token


# ============================================================================
# 1. Upload Allowlist & Magic-Byte Validation
# ============================================================================

ALLOWED_IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ALLOWED_VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".avi", ".mkv", ".webm"})
ALLOWED_MEDIA_EXTENSIONS = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS

# Explicit active-content / executable prefixes rejected unconditionally
_FORBIDDEN_TEXT_MARKERS = (
    b"<html",
    b"<!doctype",
    b"<script",
    b"<svg",
    b"<?xml",
    b"<?php",
    b"<iframe",
    b"<body",
    b"<head",
)
_FORBIDDEN_BINARY_PREFIXES = (
    b"MZ",            # Windows PE executable / DLL
    b"\x7fELF",       # Linux ELF binary
    b"#!",            # Shell / Python script shebang
    b"PK\x03\x04",    # ZIP / JAR / Office macro archive
    b"%PDF-",         # PDF document
)


def validate_upload_extension(filename: str) -> str:
    """Validate that the uploaded filename has an allowlisted image/video extension."""
    if not filename or "\x00" in filename:
        raise HTTPException(status_code=400, detail="Missing or invalid filename.")
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_MEDIA_EXTENSIONS:
        allowed_str = ", ".join(sorted(ALLOWED_MEDIA_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension '{ext or '(none)'}'. Allowed extensions: {allowed_str}.",
        )
    return ext


def validate_magic_bytes(header: bytes, ext: str) -> None:
    """
    Verify that the leading bytes of an upload match the claimed media extension
    and never represent HTML, SVG, scripts, or executables.
    """
    if not header or len(header) < 4:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Uploaded file is empty or too short to be valid media.",
        )

    # Reject executables and archives unconditionally
    for prefix in _FORBIDDEN_BINARY_PREFIXES:
        if header.startswith(prefix):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Rejected disallowed executable or archive file content.",
            )

    # Strip optional UTF-8 BOM and leading ASCII whitespace before scanning text markers
    stripped = header.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    for marker in _FORBIDDEN_TEXT_MARKERS:
        if stripped.startswith(marker) or marker in stripped[:256]:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Rejected disallowed HTML, SVG, or script file content.",
            )

    ext_lower = ext.lower()
    valid = False

    if ext_lower in (".jpg", ".jpeg"):
        valid = header.startswith(b"\xff\xd8\xff")
    elif ext_lower == ".png":
        valid = header.startswith(b"\x89PNG\r\n\x1a\n")
    elif ext_lower == ".webp":
        valid = len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    elif ext_lower in (".mp4", ".mov"):
        # ISO Base Media File Format (MP4 / QuickTime MOV) box type at bytes 4..8
        valid = len(header) >= 12 and header[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free")
    elif ext_lower == ".avi":
        valid = len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI "
    elif ext_lower in (".mkv", ".webm"):
        # Matroska / WebM EBML header
        valid = header.startswith(b"\x1a\x45\xdf\xa3")

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File content magic bytes do not match allowed '{ext_lower}' media format.",
        )


# ============================================================================
# 2. Path-Traversal Containment & Strict job_id Validation
# ============================================================================

_SAFE_ID_CHARS_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_STRICT_JOB_ID_RE = re.compile(r"^job-[0-9a-f]{12,32}$")
_SAFE_MEDIA_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


def validate_job_id(job_id: str) -> str:
    """
    Validate job_id against path traversal and enforce server-generated format.
    - Path traversal or unsafe characters -> HTTP 400
    - Safe characters that do not match generated job_id format -> HTTP 404
    """
    if not job_id or "\x00" in job_id or ".." in job_id or "/" in job_id or "\\" in job_id:
        raise HTTPException(status_code=400, detail="Invalid job identifier.")
    if not _SAFE_ID_CHARS_RE.fullmatch(job_id):
        raise HTTPException(status_code=400, detail="Invalid job identifier.")
    if not _STRICT_JOB_ID_RE.fullmatch(job_id):
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    return job_id


def safe_resolve_under(base_dir: Path, filename: str) -> Path:
    """
    Safely resolve a single filename strictly beneath base_dir using
    .resolve().is_relative_to(...) so ../ traversal or symlink escapes fail cleanly.
    """
    if (
        not filename
        or "\x00" in filename
        or ".." in filename
        or "/" in filename
        or "\\" in filename
        or Path(filename).name != filename
        or not _SAFE_MEDIA_NAME_RE.fullmatch(filename)
    ):
        raise HTTPException(status_code=400, detail="Invalid file path.")

    base_resolved = base_dir.resolve()
    candidate = (base_resolved / filename).resolve()
    if candidate == base_resolved or not candidate.is_relative_to(base_resolved):
        raise HTTPException(status_code=400, detail="Invalid file path.")
    return candidate


# ============================================================================
# 3. Strict Request Schema Validation
# ============================================================================

class JobSubmitOptions(BaseModel):
    """Strictly validated form parameters for POST /api/v1/jobs/submit."""
    model_config = ConfigDict(extra="forbid")

    style: Literal[
        "youtube_creator",
        "instagram_reel",
        "documentary_narration",
        "cinematic_overview",
    ] = "documentary_narration"
    force_fallback: bool = False
    max_objects: int = Field(default=5, ge=1, le=20)
    backend: Optional[Literal["local_gpu", "local_cpu", "kaggle"]] = None


# ============================================================================
# 4. Optional Access Token Verification
# ============================================================================

def verify_access_token(request: Request) -> None:
    """
    Enforce optional SCRIPTIFY_ACCESS_TOKEN via X-Access-Token header using
    constant-time comparison (hmac.compare_digest). Unset by default for local dev.
    """
    expected = resolve_access_token()
    if not expected:
        return
    provided = request.headers.get("X-Access-Token", "")
    if not provided or not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: missing or invalid access token.",
        )


# ============================================================================
# 5. Thread-Safe Per-IP Sliding-Window Rate Limiter
# ============================================================================

_LOOPBACK_PEERS = frozenset({"127.0.0.1", "::1"})


def get_client_ip(request: Request) -> str:
    """
    Extract client IP safely.
    Honors Cloudflare's CF-Connecting-IP header ONLY when the direct TCP peer
    is loopback (127.0.0.1 / ::1) so remote clients cannot spoof their IP.
    """
    peer_ip = request.client.host if request.client and request.client.host else ""
    if peer_ip in _LOOPBACK_PEERS:
        cf_ip = request.headers.get("CF-Connecting-IP", "").strip()
        if cf_ip:
            try:
                return str(ipaddress.ip_address(cf_ip))
            except ValueError:
                pass
    return peer_ip or "unknown"


class SlidingWindowRateLimiter:
    """Lightweight thread-safe per-IP sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[Tuple[str, str], Deque[float]] = {}

    def check(self, bucket: str, client_ip: str, max_requests: int, window_seconds: int = 60) -> None:
        """Record a request and raise HTTP 429 with Retry-After if limit is exceeded."""
        now = time.monotonic()
        cutoff = now - float(window_seconds)
        key = (bucket, client_ip)

        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please retry later.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

    def reset(self) -> None:
        """Clear all rate-limit windows (used for test isolation)."""
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def reset_rate_limiter() -> None:
    """Reset the shared API rate limiter state cleanly between tests."""
    rate_limiter.reset()


def resolve_rate_limit(env_name: str, default: int) -> int:
    """Read an integer per-minute rate limit from environment with a safe fallback."""
    raw = os.getenv(env_name, "").strip()
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return default
