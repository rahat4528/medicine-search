from sqlalchemy import Boolean, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    brand_name: Mapped[str] = mapped_column(String(160), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(160), nullable=False)
    strength: Mapped[str] = mapped_column(String(80), nullable=False)
    dosage_form: Mapped[str] = mapped_column(String(60), nullable=False)
    company: Mapped[str] = mapped_column(String(160), nullable=False)
    rx_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    searchable_text: Mapped[str] = mapped_column(Text, nullable=False)

    stock_reports = relationship(
        "StockReport", back_populates="medicine", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_medicines_lower_brand_name", func.lower(brand_name)),
        Index("ix_medicines_lower_generic_name", func.lower(generic_name)),
        Index(
            "ix_medicines_generic_strength_form",
            func.lower(generic_name),
            func.lower(strength),
            func.lower(dosage_form),
        ),
        Index(
            "ix_medicines_searchable_text_trgm",
            searchable_text,
            postgresql_using="gin",
            postgresql_ops={"searchable_text": "gin_trgm_ops"},
        ),
    )

    @staticmethod
    def build_searchable_text(
        brand_name: str,
        generic_name: str,
        strength: str,
        dosage_form: str,
        company: str = "",
    ) -> str:
        parts = [brand_name, generic_name, strength, dosage_form, company]
        return " ".join(p.strip() for p in parts if p and p.strip()).lower()
