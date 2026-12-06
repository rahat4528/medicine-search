from datetime import datetime, timezone
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from models.types import GEO_POINT_TYPE, JSONB_TYPE, parse_point_lng_lat


class Pharmacy(Base):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    location: Mapped[Any] = mapped_column(GEO_POINT_TYPE, nullable=False)
    opening_hours: Mapped[dict[str, Any]] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    is_24h: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    dashboard_token: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    stock_reports = relationship(
        "StockReport", back_populates="pharmacy", cascade="all, delete-orphan"
    )
    hold_requests = relationship(
        "HoldRequest", back_populates="pharmacy", cascade="all, delete-orphan"
    )
    ping_requests = relationship(
        "PingRequest", back_populates="pharmacy", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_pharmacies_location_gist", location, postgresql_using="gist"),
        Index("ix_pharmacies_dashboard_token", dashboard_token, unique=True),
        Index("ix_pharmacies_telegram_chat_id", telegram_chat_id),
    )

    @property
    def coords(self) -> tuple[float, float]:
        """Return (lat, lng)."""
        lng, lat = parse_point_lng_lat(self.location)
        return lat, lng
