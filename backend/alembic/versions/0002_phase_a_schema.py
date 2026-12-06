"""align pharmacies schema with lat/lng/status/license/token_hash and add search_events

Revision ID: 0002_phase_a_schema
Revises: 0001_initial_schema
Create Date: 2026-12-06 15:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from geoalchemy2 import Geography

from alembic import op

revision: str = "0002_phase_a_schema"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_pg() -> bool:
    return op.get_context().dialect.name == "postgresql"


def upgrade() -> None:
    is_pg = _is_pg()

    pharmacy_status_enum = sa.Enum("pending", "approved", "rejected", name="pharmacy_status")
    if is_pg:
        pharmacy_status_enum.create(op.get_bind(), checkfirst=True)

    op.drop_index("ix_pharmacies_dashboard_token", table_name="pharmacies")
    with op.batch_alter_table("pharmacies") as batch_op:
        batch_op.alter_column(
            "dashboard_token",
            new_column_name="dashboard_token_hash",
            existing_type=sa.String(length=128),
            existing_nullable=False,
        )
        batch_op.alter_column(
            "location",
            existing_type=(
                Geography(geometry_type="POINT", srid=4326, spatial_index=False)
                if is_pg
                else sa.String(64)
            ),
            nullable=True,
        )
        batch_op.add_column(sa.Column("lat", sa.Float(), nullable=False, server_default="0.0"))
        batch_op.add_column(sa.Column("lng", sa.Float(), nullable=False, server_default="0.0"))
        batch_op.add_column(sa.Column("license_number", sa.String(length=80), nullable=True))
        batch_op.add_column(
            sa.Column(
                "status",
                pharmacy_status_enum,
                nullable=False,
                server_default="approved",
            )
        )

    op.create_index(
        "ix_pharmacies_dashboard_token_hash",
        "pharmacies",
        ["dashboard_token_hash"],
        unique=True,
    )
    op.create_index("ix_pharmacies_status", "pharmacies", ["status"])
    op.create_index("ix_pharmacies_lat_lng", "pharmacies", ["lat", "lng"])

    op.create_table(
        "search_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "medicine_id",
            sa.Integer(),
            sa.ForeignKey("medicines.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("area_cell", sa.String(length=32), nullable=False),
        sa.Column("found_any", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_search_events_created_at_found",
        "search_events",
        ["created_at", "found_any"],
    )
    op.create_index(
        "ix_search_events_area_cell_medicine",
        "search_events",
        ["area_cell", "medicine_id"],
    )


def downgrade() -> None:
    is_pg = _is_pg()

    op.drop_index("ix_search_events_area_cell_medicine", table_name="search_events")
    op.drop_index("ix_search_events_created_at_found", table_name="search_events")
    op.drop_table("search_events")

    op.drop_index("ix_pharmacies_lat_lng", table_name="pharmacies")
    op.drop_index("ix_pharmacies_status", table_name="pharmacies")
    op.drop_index("ix_pharmacies_dashboard_token_hash", table_name="pharmacies")

    with op.batch_alter_table("pharmacies") as batch_op:
        batch_op.drop_column("status")
        batch_op.drop_column("license_number")
        batch_op.drop_column("lng")
        batch_op.drop_column("lat")
        batch_op.alter_column(
            "location",
            existing_type=(
                Geography(geometry_type="POINT", srid=4326, spatial_index=False)
                if is_pg
                else sa.String(64)
            ),
            nullable=False,
        )
        batch_op.alter_column(
            "dashboard_token_hash",
            new_column_name="dashboard_token",
            existing_type=sa.String(length=128),
            existing_nullable=False,
        )

    op.create_index("ix_pharmacies_dashboard_token", "pharmacies", ["dashboard_token"], unique=True)

    if is_pg:
        op.execute("DROP TYPE IF EXISTS pharmacy_status")
