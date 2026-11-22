"""
Scriptify FastAPI Application Factory.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from scriptify.api.routes import router
from scriptify.core.config import settings
from scriptify.core.logging import get_logger

logger = get_logger("api.app")


def create_app() -> FastAPI:
    """Instantiate and configure the FastAPI web service."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Multimodal Creator-Assistance System with Learned Selective Knowledge Enrichment (VKOS)",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS configuration for web clients
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount static assets (CSS, JS, icons)
    static_dir = settings.base_dir / "scriptify" / "web" / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Include routes
    app.include_router(router)

    logger.info(f"{settings.app_name} initialized successfully (Backend: {settings.backend}).")
    return app


app = create_app()
