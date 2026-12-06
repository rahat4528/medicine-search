from fastapi import APIRouter

from app.config import get_settings
from schemas.health import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        timezone=settings.timezone,
        distance_backend=settings.distance_backend,
        default_center={
            "lat": settings.default_center_lat,
            "lng": settings.default_center_lng,
        },
        default_radius_m=settings.default_radius_m,
        llm_cleanup_enabled=bool(settings.llm_cleanup and settings.llm_api_key),
        telegram_configured=bool(settings.telegram_bot_token),
    )
