from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from models.enums import HoldStatus
from models.types import INT_ARRAY_TYPE


def default_hold_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=30)


class HoldRequest(Base):
    __tablename__ = "hold_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False
    )
    medicine_ids: Mapped[list[int]] = mapped_column(INT_ARRAY_TYPE, nullable=False)
    patient_first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    patient_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    session_id: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[HoldStatus] = mapped_column(
        Enum(HoldStatus, name="hold_status"),
        nullable=False,
        default=HoldStatus.pending,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=default_hold_expiry,
    )
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pharmacy = relationship("Pharmacy", back_populates="hold_requests")

    __table_args__ = (
        Index("ix_hold_requests_pharmacy_status", pharmacy_id, status),
        Index("ix_hold_requests_status_expires_at", status, expires_at),
        Index("ix_hold_requests_session_id", session_id),
    )
