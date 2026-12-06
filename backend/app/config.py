from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Medicine Search (Oushudh Khoj)"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./medicine_search_dev.db"
    distance_backend: Literal["postgis", "haversine"] = "postgis"

    # Default center: Gulshan, Dhaka
    default_center_lat: float = 23.7925
    default_center_lng: float = 90.4143
    default_radius_m: int = 3000
    max_radius_m: int = 15000
    timezone: str = "Asia/Dhaka"

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    # OCR & Optional LLM cleanup (app works fully without any LLM key)
    tesseract_cmd: str = ""
    ocr_languages: str = "eng+ben"
    llm_cleanup: bool = False
    llm_api_key: str = ""
    llm_api_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"

    # Optional Telegram bot (app works fully via /sim without any token)
    telegram_bot_token: str = ""
    telegram_webhook_secret: str = ""

    # Admin & Security
    admin_token: str = "dev-admin-token-change-in-prod"
    rate_limit_enabled: bool = True
    hold_expiry_minutes: int = 30
    phone_retention_hours: int = 24
    ping_cooldown_minutes: int = 15

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        ZoneInfo(v)
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def tzinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
