from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Medicine, Pharmacy, PharmacyStatus
from models.types import make_point_value
from seed.seed_data import seed_database


def test_crowd_reports_update_confidence_within_cap_and_enforce_10m_limit(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=True)
    med = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()

    # Fresh pharmacy with NO prior reports for Napa
    pharm = Pharmacy(
        name="Crowd Test Pharmacy",
        address="Gulshan",
        phone="+8801700000999",
        lat=23.7925,
        lng=90.4143,
        location=make_point_value(90.4143, 23.7925, for_postgres=False),
        opening_hours={"sun": "00:00-23:59"},
        is_24h=True,
        dashboard_token_hash="crowd-test-tok",
        status=PharmacyStatus.approved,
    )
    db_session.add(pharm)
    db_session.commit()

    r1 = client.post(
        "/api/reports/crowd",
        json={
            "pharmacy_id": pharm.id,
            "medicine_id": med.id,
            "found": True,
            "session_id": "visitor-a",
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()
    # Crowd-only capped at 0.55 ("unconfirmed", never "likely_in_stock")
    assert b1["score"] == 0.55
    assert b1["status_code"] == "unconfirmed"
    assert b1["sources"] == ["crowd"]

    # Same session within 10 min -> 429
    r_dup = client.post(
        "/api/reports/crowd",
        json={
            "pharmacy_id": pharm.id,
            "medicine_id": med.id,
            "found": True,
            "session_id": "visitor-a",
        },
    )
    assert r_dup.status_code == 429

    # Different session reporting "Not there" drops confidence below 0
    r2 = client.post(
        "/api/reports/crowd",
        json={
            "pharmacy_id": pharm.id,
            "medicine_id": med.id,
            "found": False,
            "session_id": "visitor-b",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["score"] < 0.2
