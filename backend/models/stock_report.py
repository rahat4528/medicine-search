from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, desc
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from models.enums import StockSource, StockStatus


class StockReport(Base):
    __tablename__ = "stock_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pharmacy_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=False
    )
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[StockStatus] = mapped_column(
        Enum(StockStatus, name="stock_status"), nullable=False
    )
    source: Mapped[StockSource] = mapped_column(
        Enum(StockSource, name="stock_source"), nullable=False
    )
    reporter_session: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    pharmacy = relationship("Pharmacy", back_populates="stock_reports")
    medicine = relationship("Medicine", back_populates="stock_reports")

    __table_args__ = (
        Index(
            "ix_stock_reports_pharmacy_medicine_reported_at",
            pharmacy_id,
            medicine_id,
            desc(reported_at),
        ),
        Index(
            "ix_stock_reports_crowd_rate",
            pharmacy_id,
            medicine_id,
            reporter_session,
            reported_at,
        ),
    )
