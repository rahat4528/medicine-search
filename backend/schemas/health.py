from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    app_name: str
    timezone: str
    distance_backend: str
    default_center: dict[str, float]
    default_radius_m: int
    llm_cleanup_enabled: bool
    telegram_configured: bool
