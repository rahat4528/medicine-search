from datetime import datetime, timezone
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Float, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from models.enums import PharmacyStatus
from models.types import GEO_POINT_TYPE, JSONB_TYPE


class Pharmacy(Base):
    __tablename__ = "pharmacies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    address: Mapped[str] = mapped_column(String(300), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lng: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[Any | None] = mapped_column(GEO_POINT_TYPE, nullable=True)
    opening_hours: Mapped[dict[str, Any]] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    is_24h: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    license_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True, unique=True)
    dashboard_token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[PharmacyStatus] = mapped_column(
        Enum(PharmacyStatus, name="pharmacy_status"),
        nullable=False,
        default=PharmacyStatus.approved,
    )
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
        Index("ix_pharmacies_dashboard_token_hash", dashboard_token_hash, unique=True),
        Index("ix_pharmacies_telegram_chat_id", telegram_chat_id),
        Index("ix_pharmacies_status", status),
        Index("ix_pharmacies_lat_lng", lat, lng),
    )

    @property
    def coords(self) -> tuple[float, float]:
        """Return (lat, lng)."""
        return self.lat, self.lng
