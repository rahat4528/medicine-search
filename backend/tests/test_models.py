import hashlib
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from models import (
    HoldRequest,
    HoldStatus,
    Medicine,
    Pharmacy,
    PingRequest,
    PingStatus,
    StockReport,
    StockSource,
    StockStatus,
)
from models.types import make_point_value, parse_point_lng_lat


def test_models_crud_and_relationships(db_session: Session):
    med = Medicine(
        brand_name="Napa",
        generic_name="Paracetamol",
        strength="500 mg",
        dosage_form="Tablet",
        company="Beximco Pharmaceuticals",
        rx_required=False,
        searchable_text=Medicine.build_searchable_text(
            "Napa", "Paracetamol", "500 mg", "Tablet", "Beximco Pharmaceuticals"
        ),
    )
    db_session.add(med)
    db_session.flush()

    pharm = Pharmacy(
        name="Gulshan Care Pharmacy",
        address="Road 45, Gulshan-2, Dhaka",
        phone="+8801700000001",
        location=make_point_value(90.4143, 23.7925, for_postgres=False),
        opening_hours={"mon": "09:00-23:00"},
        is_24h=False,
        dashboard_token=hashlib.sha256(b"demo-token-1").hexdigest(),
        is_verified=True,
    )
    db_session.add(pharm)
    db_session.flush()

    assert pharm.coords == (23.7925, 90.4143)
    assert parse_point_lng_lat(pharm.location) == (90.4143, 23.7925)

    report = StockReport(
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        status=StockStatus.in_stock,
        source=StockSource.owner_dashboard,
        reported_at=datetime.now(timezone.utc),
    )
    hold = HoldRequest(
        pharmacy_id=pharm.id,
        medicine_ids=[med.id],
        patient_first_name="Rahim",
        patient_phone="+8801700009999",
        session_id="sess-1",
        status=HoldStatus.pending,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    ping = PingRequest(
        pharmacy_id=pharm.id,
        medicine_ids=[med.id],
        status=PingStatus.pending,
    )
    db_session.add_all([report, hold, ping])
    db_session.commit()

    db_session.refresh(pharm)
    assert len(pharm.stock_reports) == 1
    assert len(pharm.hold_requests) == 1
    assert len(pharm.ping_requests) == 1
    assert pharm.hold_requests[0].medicine_ids == [med.id]


def test_alembic_postgres_sql_generation():
    """Verify Alembic migration generates valid PostgreSQL + PostGIS + pg_trgm DDL."""
    backend_dir = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-x",
            "url=postgresql+psycopg://medicine:medicine@localhost:5432/medicine_search",
            "upgrade",
            "head",
            "--sql",
        ],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    sql = result.stdout
    assert "CREATE EXTENSION IF NOT EXISTS postgis" in sql
    assert "CREATE EXTENSION IF NOT EXISTS pg_trgm" in sql
    assert "gin_trgm_ops" in sql
    assert "geography(POINT,4326)" in sql
    assert "USING gist (location)" in sql
    assert "ix_stock_reports_pharmacy_medicine_reported_at" in sql


def test_alembic_upgrade_and_downgrade_sqlite(tmp_path):
    """Verify Alembic upgrade and downgrade execute cleanly end-to-end."""
    backend_dir = Path(__file__).resolve().parents[1]
    db_url = f"sqlite:///{(tmp_path / 'alembic_test.db').as_posix()}"

    up = subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"url={db_url}", "upgrade", "head"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert up.returncode == 0, up.stderr

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"url={db_url}", "downgrade", "base"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    assert down.returncode == 0, down.stderr
