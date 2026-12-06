"""initial schema with medicines, pharmacies, stock_reports, hold_requests, ping_requests

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-06 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_pg() -> bool:
    return op.get_context().dialect.name == "postgresql"


def upgrade() -> None:
    is_pg = _is_pg()

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    stock_status_enum = sa.Enum("in_stock", "low", "out_of_stock", name="stock_status")
    stock_source_enum = sa.Enum(
        "owner_dashboard", "ping_reply", "csv_upload", "crowd", name="stock_source"
    )
    hold_status_enum = sa.Enum(
        "pending", "accepted", "declined", "expired", "cancelled", name="hold_status"
    )
    ping_status_enum = sa.Enum("pending", "answered", "expired", name="ping_status")

    location_type = (
        Geography(geometry_type="POINT", srid=4326, spatial_index=False) if is_pg else sa.String(64)
    )
    json_type = postgresql.JSONB(astext_type=sa.Text()) if is_pg else sa.JSON()
    int_array_type = postgresql.ARRAY(sa.Integer()) if is_pg else sa.JSON()

    op.create_table(
        "medicines",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("brand_name", sa.String(length=160), nullable=False),
        sa.Column("generic_name", sa.String(length=160), nullable=False),
        sa.Column("strength", sa.String(length=80), nullable=False),
        sa.Column("dosage_form", sa.String(length=60), nullable=False),
        sa.Column("company", sa.String(length=160), nullable=False),
        sa.Column("rx_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("searchable_text", sa.Text(), nullable=False),
    )

    op.execute("CREATE INDEX ix_medicines_lower_brand_name ON medicines (lower(brand_name))")
    op.execute("CREATE INDEX ix_medicines_lower_generic_name ON medicines (lower(generic_name))")
    op.execute(
        "CREATE INDEX ix_medicines_generic_strength_form "
        "ON medicines (lower(generic_name), lower(strength), lower(dosage_form))"
    )
    if is_pg:
        op.execute(
            "CREATE INDEX ix_medicines_searchable_text_trgm "
            "ON medicines USING gin (searchable_text gin_trgm_ops)"
        )

    op.create_table(
        "pharmacies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.String(length=300), nullable=False),
        sa.Column("phone", sa.String(length=40), nullable=False),
        sa.Column("location", location_type, nullable=False),
        sa.Column("opening_hours", json_type, nullable=False),
        sa.Column("is_24h", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("telegram_chat_id", sa.BigInteger(), nullable=True, unique=True),
        sa.Column("dashboard_token", sa.String(length=128), nullable=False, unique=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    if is_pg:
        op.execute("CREATE INDEX ix_pharmacies_location_gist ON pharmacies USING gist (location)")
    op.create_index("ix_pharmacies_dashboard_token", "pharmacies", ["dashboard_token"], unique=True)
    op.create_index("ix_pharmacies_telegram_chat_id", "pharmacies", ["telegram_chat_id"])

    op.create_table(
        "stock_reports",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "pharmacy_id",
            sa.Integer(),
            sa.ForeignKey("pharmacies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "medicine_id",
            sa.Integer(),
            sa.ForeignKey("medicines.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", stock_status_enum, nullable=False),
        sa.Column("source", stock_source_enum, nullable=False),
        sa.Column("reporter_session", sa.String(length=128), nullable=True),
        sa.Column(
            "reported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute(
        "CREATE INDEX ix_stock_reports_pharmacy_medicine_reported_at "
        "ON stock_reports (pharmacy_id, medicine_id, reported_at DESC)"
    )
    op.create_index(
        "ix_stock_reports_crowd_rate",
        "stock_reports",
        ["pharmacy_id", "medicine_id", "reporter_session", "reported_at"],
    )

    op.create_table(
        "hold_requests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "pharmacy_id",
            sa.Integer(),
            sa.ForeignKey("pharmacies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("medicine_ids", int_array_type, nullable=False),
        sa.Column("patient_first_name", sa.String(length=80), nullable=False),
        sa.Column("patient_phone", sa.String(length=32), nullable=True),
        sa.Column("session_id", sa.String(length=128), nullable=False),
        sa.Column("status", hold_status_enum, nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_hold_requests_pharmacy_status", "hold_requests", ["pharmacy_id", "status"])
    op.create_index("ix_hold_requests_status_expires_at", "hold_requests", ["status", "expires_at"])
    op.create_index("ix_hold_requests_session_id", "hold_requests", ["session_id"])

    op.create_table(
        "ping_requests",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "pharmacy_id",
            sa.Integer(),
            sa.ForeignKey("pharmacies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("medicine_ids", int_array_type, nullable=False),
        sa.Column("status", ping_status_enum, nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_ping_requests_pharmacy_created_at", "ping_requests", ["pharmacy_id", "created_at"]
    )
    op.create_index("ix_ping_requests_pharmacy_status", "ping_requests", ["pharmacy_id", "status"])


def downgrade() -> None:
    is_pg = _is_pg()

    op.drop_table("ping_requests")
    op.drop_table("hold_requests")
    op.drop_table("stock_reports")
    op.drop_table("pharmacies")
    op.drop_table("medicines")

    if is_pg:
        for enum_name in ("ping_status", "hold_status", "stock_source", "stock_status"):
            op.execute(f"DROP TYPE IF EXISTS {enum_name}")
