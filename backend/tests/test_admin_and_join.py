from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from models import (
    HoldRequest,
    HoldStatus,
    Medicine,
    SearchEvent,
    StockReport,
    StockSource,
    StockStatus,
)
from seed.seed_data import seed_database
from services.search_service import compute_pharmacy_reliability


def test_pharmacy_join_admin_approve_update_stock_and_search(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=True)
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()

    # Public join creates pending pharmacy
    join_res = client.post(
        "/api/pharmacies/join",
        json={
            "name": "New Gulshan Life Pharmacy",
            "address": "Road 90, Gulshan-2, Dhaka",
            "phone": "+8801700000777",
            "lat": 23.7926,
            "lng": 90.4144,
            "license_number": "DGDA-NEW-777",
            "is_24h": True,
        },
    )
    assert join_res.status_code == 200
    new_pid = join_res.json()["pharmacy_id"]
    assert join_res.json()["status"] == "pending"

    # Pending pharmacy must NOT appear in search
    search_pending = client.post(
        "/api/search",
        json={"lat": 23.7925, "lng": 90.4143, "radius_m": 3000, "medicine_ids": [napa.id], "page_size": 30},
    ).json()
    assert all(r["pharmacy_id"] != new_pid for r in search_pending["results"])

    # Admin auth failure
    assert client.get("/api/admin/pharmacies").status_code == 401
    assert (
        client.get("/api/admin/pharmacies", headers={"X-Admin-Token": "bad-token"}).status_code
        == 401
    )

    admin_headers = {"X-Admin-Token": get_settings().admin_token}
    pending_list = client.get(
        "/api/admin/pharmacies?status=pending", headers=admin_headers
    ).json()
    assert any(p["id"] == new_pid for p in pending_list)

    # Approve and get magic dashboard token
    app_res = client.post(f"/api/admin/pharmacies/{new_pid}/approve", headers=admin_headers)
    assert app_res.status_code == 200
    app_body = app_res.json()
    assert app_body["status"] == "approved"
    assert app_body["is_verified"] is True
    token = app_body["dashboard_token"]

    # New pharmacy updates stock via dashboard token
    stock_res = client.post(
        "/api/pharmacy/stock",
        headers={"X-Pharmacy-Token": token},
        json={"medicine_id": napa.id, "status": "in_stock"},
    )
    assert stock_res.status_code == 200

    # Now appears in search as Verified
    search_approved = client.post(
        "/api/search",
        json={"lat": 23.7925, "lng": 90.4143, "radius_m": 3000, "medicine_ids": [napa.id], "page_size": 30},
    ).json()
    found = next(r for r in search_approved["results"] if r["pharmacy_id"] == new_pid)
    assert found["is_verified"] is True
    assert found["medicines"][0]["status_code"] == "likely_in_stock"


def test_reliable_badge_requires_10_points_and_80_percent_agreement(db_session: Session):
    seed_database(db_session, demo_reset=True)
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()

    # Use pharmacy #6
    p6_id = 6
    now = datetime.now(timezone.utc)
    db_session.add(
        StockReport(
            pharmacy_id=p6_id,
            medicine_id=napa.id,
            status=StockStatus.in_stock,
            source=StockSource.owner_dashboard,
            reported_at=now - timedelta(hours=1),
        )
    )
    # Add 9 agreeing holds + 1 disagreeing hold = 9/10 = 90% >= 80%
    for i in range(10):
        db_session.add(
            HoldRequest(
                pharmacy_id=p6_id,
                medicine_ids=[napa.id],
                patient_first_name=f"P{i}",
                session_id=f"rel-{i}",
                status=HoldStatus.accepted if i < 9 else HoldStatus.declined,
                created_at=now,
                expires_at=now + timedelta(minutes=30),
                responded_at=now,
            )
        )
    db_session.commit()

    rel_map = compute_pharmacy_reliability(db_session, [p6_id])
    assert rel_map[p6_id] is True


def test_demand_insights_aggregates_unavailable_searches(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)
    med = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Actrapid")
    ).scalar_one()

    for _ in range(3):
        db_session.add(
            SearchEvent(medicine_id=med.id, area_cell="23.79_90.41", found_any=False)
        )
    db_session.add(SearchEvent(medicine_id=med.id, area_cell="23.79_90.41", found_any=True))
    db_session.commit()

    admin_headers = {"X-Admin-Token": get_settings().admin_token}
    res = client.get("/api/admin/insights?days=7", headers=admin_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total_events"] >= 4
    actrapid_row = next(r for r in body["items"] if r["medicine_id"] == med.id)
    assert actrapid_row["area_cell"] == "23.79_90.41"
    assert actrapid_row["unavailable_count"] == 3
    assert actrapid_row["total_searches"] == 4
