"""FastAPI application entry point for Foshol Khata."""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.admin.inspector import router as admin_router
from app.config import Settings, get_settings


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title="Foshol Khata API",
        version="0.1.0",
        description="Voice-first crop diary and cyclone-resilience advisor for West Bengal farmers.",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get("/healthz", tags=["system"])
    def healthz(cfg: Annotated[Settings, Depends(get_settings)]) -> dict[str, object]:
        """Liveness check endpoint."""
        return {
            "status": "ok",
            "service": "foshol-khata",
            "version": "0.1.0",
            "demo_mode": cfg.demo_mode,
        }

    application.include_router(admin_router)
    return application


app = create_app()
