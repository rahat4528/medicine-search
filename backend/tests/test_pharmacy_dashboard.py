from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Medicine
from seed.seed_data import seed_database


def test_pharmacy_auth_failures(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)

    # Missing token -> 401
    assert client.get("/api/pharmacy/me").status_code == 401
    # Invalid token -> 401
    assert (
        client.get("/api/pharmacy/me", headers={"X-Pharmacy-Token": "wrong-token"}).status_code
        == 401
    )
    assert (
        client.post(
            "/api/pharmacy/stock",
            headers={"X-Pharmacy-Token": "wrong-token"},
            json={"medicine_id": 1, "status": "in_stock"},
        ).status_code
        == 401
    )


def test_dashboard_stock_toggle_updates_search_immediately(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=True)
    azithro = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Azithrocin")
    ).scalar_one()

    # Pharmacy 2 (Banani Life Care Pharmacy, token demo-pharmacy-2) starts with Azithrocin out_of_stock
    before = client.post(
        "/api/search",
        json={
            "lat": 23.7925,
            "lng": 90.4143,
            "radius_m": 3000,
            "medicine_ids": [azithro.id],
            "include_alternatives": False,
            "page_size": 30,
        },
    ).json()
    banani_before = next(
        r for r in before["results"] if r["name"] == "Banani Life Care Pharmacy"
    )
    assert banani_before["medicines"][0]["status_code"] == "likely_out"

    # Toggle Azithrocin to in_stock via dashboard
    res = client.post(
        "/api/pharmacy/stock",
        headers={"X-Pharmacy-Token": "demo-pharmacy-2"},
        json={"medicine_id": azithro.id, "status": "in_stock"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "in_stock"

    # Search reflects the change immediately
    after = client.post(
        "/api/search",
        json={
            "lat": 23.7925,
            "lng": 90.4143,
            "radius_m": 3000,
            "medicine_ids": [azithro.id],
            "include_alternatives": False,
            "page_size": 30,
        },
    ).json()
    banani_after = next(
        r for r in after["results"] if r["name"] == "Banani Life Care Pharmacy"
    )
    assert banani_after["medicines"][0]["status_code"] == "likely_in_stock"
    assert banani_after["medicines"][0]["score"] == 1.0


def test_dashboard_hours_and_bulk_csv_preview_apply_and_row_limit(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=True)
    headers = {"X-Pharmacy-Token": "demo-pharmacy-1"}

    me = client.get("/api/pharmacy/me?q=Napa", headers=headers)
    assert me.status_code == 200
    assert me.json()["name"] == "Gulshan 24/7 Seba Pharmacy"
    assert len(me.json()["medicines"]) >= 1

    # Update hours
    hrs = client.put(
        "/api/pharmacy/hours",
        headers=headers,
        json={"is_24h": False, "opening_hours": {"mon": "08:00-22:00"}},
    )
    assert hrs.status_code == 200
    assert hrs.json()["is_24h"] is False
    assert hrs.json()["opening_hours"]["mon"] == "08:00-22:00"

    # CSV preview (apply=false)
    csv_body = (
        "brand,strength,status\n"
        "Napa,500 mg,in_stock\n"
        "Sergel,20 mg,low\n"
        "UnknownFakeMed999,10 mg,in_stock\n"
    ).encode("utf-8")

    preview = client.post(
        "/api/pharmacy/stock/bulk-csv",
        headers=headers,
        files={"file": ("stock.csv", csv_body, "text/csv")},
        data={"apply": "false"},
    )
    assert preview.status_code == 200
    p_data = preview.json()
    assert p_data["total_rows"] == 3
    assert p_data["applied"] is False
    assert p_data["applied_count"] == 0
    assert len(p_data["matched"]) == 2
    assert len(p_data["unmatched"]) == 1

    # CSV apply (apply=true)
    applied = client.post(
        "/api/pharmacy/stock/bulk-csv",
        headers=headers,
        files={"file": ("stock.csv", csv_body, "text/csv")},
        data={"apply": "true"},
    )
    assert applied.status_code == 200
    assert applied.json()["applied"] is True
    assert applied.json()["applied_count"] == 2

    # > 5000 rows rejected
    too_many = ("brand,strength,status\n" + ("Napa,500 mg,in_stock\n" * 5001)).encode("utf-8")
    over = client.post(
        "/api/pharmacy/stock/bulk-csv",
        headers=headers,
        files={"file": ("big.csv", too_many, "text/csv")},
        data={"apply": "false"},
    )
    assert over.status_code == 400
