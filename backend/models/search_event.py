from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SearchEvent(Base):
    """Anonymous medicine availability event rounded to ~1 km area grid.

    Stores NO session ID, NO user identifier, and NO exact coordinates.
    """

    __tablename__ = "search_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False
    )
    area_cell: Mapped[str] = mapped_column(String(32), nullable=False)
    found_any: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    medicine = relationship("Medicine")

    __table_args__ = (
        Index("ix_search_events_created_at_found", created_at, found_any),
        Index("ix_search_events_area_cell_medicine", area_cell, medicine_id),
    )
