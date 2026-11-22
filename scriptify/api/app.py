"""
Scriptify FastAPI Application Factory (Hardened Web Layer — Phase C-SEC).
"""

from typing import Optional
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from scriptify.api.routes import router
from scriptify.core.config import (
    resolve_allowed_origins,
    resolve_public_mode,
    settings,
)
from scriptify.core.logging import get_logger

logger = get_logger("api.app")

# Content-Security-Policy compatible with Scriptify's zero-CDN local CSS/JS and blob: previews
SCRIPTIFY_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' blob: data:; "
    "media-src 'self' blob:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": SCRIPTIFY_CSP,
}


def _apply_security_headers(response: Response) -> Response:
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach security headers on every response and catch unhandled exceptions safely."""

    async def dispatch(self, request: Request, call_next) -> Response:
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled server exception during request processing")
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error"},
            )
        return _apply_security_headers(response)


def create_app(public_mode: Optional[bool] = None) -> FastAPI:
    """Instantiate and configure the hardened FastAPI web service."""
    is_public = resolve_public_mode() if public_mode is None else bool(public_mode)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Multimodal Creator-Assistance System with Learned Selective Knowledge Enrichment (VKOS)",
        debug=False if is_public else settings.debug,
        docs_url=None if is_public else "/docs",
        redoc_url=None if is_public else "/redoc",
        openapi_url=None if is_public else "/openapi.json",
    )

    # Explicit CORS origins (never wildcard '*' with allow_credentials=True)
    allowed_origins = resolve_allowed_origins()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Access-Token"],
    )

    # Global security headers + safe 500 fallback
    app.add_middleware(SecurityHeadersMiddleware)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception caught by FastAPI exception handler")
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )
        return _apply_security_headers(response)

    # Mount static assets (CSS, JS, icons)
    static_dir = settings.base_dir / "scriptify" / "web" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Include routes
    app.include_router(router)

    logger.info(
        f"{settings.app_name} initialized successfully "
        f"(Backend: {settings.backend}, PublicMode: {is_public})."
    )
    return app


app = create_app()
