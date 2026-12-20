"""FastAPI application entry point for Foshol Khata."""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.admin.inspector import router as admin_router
from app.config import Settings, get_settings
from app.rate_limit import MinuteLimit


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
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Admin-Token"],
    )

    public = MinuteLimit(120)
    admin = MinuteLimit(90)
    application.state.invalid_tokens = MinuteLimit(5)
    application.state.controls = MinuteLimit(10)

    @application.middleware("http")
    async def protect(request: Request, call_next):
        private = request.scope["path"].startswith("/admin")
        peer = request.client.host if request.client else "unknown"
        retry = (admin if private else public).take(peer)
        if retry:
            return JSONResponse(
                {"detail": "Too many requests"},
                429,
                headers={"Retry-After": str(retry), "Cache-Control": "no-store"},
            )
        if private:
            # Inspector clients send fixed-length JSON. Do not buffer arbitrary streams.
            size = request.headers.get("content-length", "0")
            if (
                "transfer-encoding" in request.headers
                or len(size) > 5
                or not size.isascii()
                or not size.isdecimal()
                or int(size) > 4096
            ):
                return JSONResponse(
                    {"detail": "Invalid request size"}, 413, headers={"Cache-Control": "no-store"}
                )
        response = await call_next(request)
        if private:
            response.headers["Cache-Control"] = "private, no-store"
        return response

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
