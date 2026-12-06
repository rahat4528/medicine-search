from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from models.enums import PingStatus
from models.types import INT_ARRAY_TYPE


class PingRequest(Base):
    __tablename__ = "ping_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False
    )
    medicine_ids: Mapped[list[int]] = mapped_column(INT_ARRAY_TYPE, nullable=False)
    status: Mapped[PingStatus] = mapped_column(
        Enum(PingStatus, name="ping_status"),
        nullable=False,
        default=PingStatus.pending,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pharmacy = relationship("Pharmacy", back_populates="ping_requests")

    __table_args__ = (
        Index("ix_ping_requests_pharmacy_created_at", pharmacy_id, created_at),
        Index("ix_ping_requests_pharmacy_status", pharmacy_id, status),
    )
