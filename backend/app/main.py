import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import inspect

from app.config import get_settings
from app.database import get_session_factory
from app.limiter import limiter
from app.logging_config import configure_logging
from routers.admin import router as admin_router
from routers.bot import router as bot_router
from routers.health import router as health_router
from routers.holds import router as holds_router
from routers.medicines import router as medicines_router
from routers.ocr import router as ocr_router
from routers.pharmacy import router as pharmacy_router
from routers.pings import router as pings_router
from routers.reports import router as reports_router
from routers.search import router as search_router
from routers.sim import router as sim_router
from services.hold_service import run_hold_maintenance

logger = logging.getLogger("medicine_search.api")


async def _hold_maintenance_loop(stop_event: asyncio.Event) -> None:
    session_factory = get_session_factory()
    while not stop_event.is_set():
        try:
            with session_factory() as db:
                if inspect(db.get_bind()).has_table("hold_requests"):
                    run_hold_maintenance(db)
        except Exception:
            logger.exception("hold_maintenance_error")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=60.0)
        except asyncio.TimeoutError:
            continue


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop_event = asyncio.Event()
    task = asyncio.create_task(_hold_maintenance_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        description="Know before you go. Find which nearby pharmacy actually has your medicine in stock.",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    app.add_middleware(SlowAPIMiddleware)

    @app.middleware("http")
    async def request_logging_and_headers(request: Request, call_next):
        request_id = str(uuid.uuid4())[:8]
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(self)"
        if request.url.path.startswith(("/api/prescription", "/api/holds", "/api/admin")):
            response.headers["Cache-Control"] = "no-store"

        logger.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "unknown",
            },
        )
        return response

    app.include_router(health_router)
    app.include_router(medicines_router)
    app.include_router(search_router)
    app.include_router(pharmacy_router)
    app.include_router(holds_router)
    app.include_router(pings_router)
    app.include_router(reports_router)
    app.include_router(ocr_router)
    app.include_router(sim_router)
    app.include_router(bot_router)
    app.include_router(admin_router)
    return app


app = create_app()
