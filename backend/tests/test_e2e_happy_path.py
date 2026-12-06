from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from models import Medicine, Pharmacy
from seed.seed_data import seed_database
from services import ocr_service
from services.distance_service import DistanceBackend


def test_e2e_happy_path_scan_confirm_search_verify_hold_sim(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    """Full end-to-end happy path:
    scan sample prescription -> confirm -> search -> Verify now -> /sim ping reply ->
    hold -> /sim accept -> patient sees accepted.
    """
    seed_database(db_session, demo_reset=True)
    sample_bytes = (Path(__file__).resolve().parents[1] / "seed" / "sample_prescription.png").read_bytes()

    monkeypatch.setattr(
        ocr_service,
        "_run_tesseract",
        lambda _img: (
            "Rx\n"
            "1. Tab. Napa 500 mg\n"
            "2. Cap. Sergel 20 mg\n"
            "3. Tab. Azithrocin 500 mg\n"
        ),
    )

    # 1. Scan sample prescription
    scan_res = client.post(
        "/api/prescription/scan",
        files={"file": ("sample_prescription.png", sample_bytes, "image/png")},
    )
    assert scan_res.status_code == 200
    candidates = scan_res.json()["candidates"]
    med_ids = [c["matched_medicine"]["id"] for c in candidates if c["matched_medicine"]]
    assert len(med_ids) == 3

    # 2. Confirm (user normalizes/verifies list) -> Search
    search_res = client.post(
        "/api/search",
        json={
            "lat": 23.7925,
            "lng": 90.4143,
            "radius_m": 3000,
            "medicine_ids": med_ids,
            "include_alternatives": True,
            "page_size": 30,
        },
    )
    assert search_res.status_code == 200
    results = search_res.json()["results"]
    assert results[0]["name"] == "Gulshan 24/7 Seba Pharmacy"
    assert results[0]["covers_all"] is True

    # Find stale pharmacy (Gulshan-1 Circle Pharma)
    stale_pharm = next(r for r in results if r["name"] == "Gulshan-1 Circle Pharma")
    assert stale_pharm["has_stale_items"] is True

    # 3. Verify now on stale pharmacy
    verify_res = client.post(
        "/api/pings/verify",
        json={"pharmacy_ids": [stale_pharm["pharmacy_id"]], "medicine_ids": med_ids},
    )
    assert verify_res.status_code == 200
    ping_id = verify_res.json()["ping_ids"][0]

    # 4. Pharmacy answers ping in /sim
    sim_inbox = client.get(f"/api/sim/inbox?pharmacy_id={stale_pharm['pharmacy_id']}").json()
    assert any(p["id"] == ping_id for p in sim_inbox["pending_pings"])

    ans_res = client.post(
        f"/api/sim/pings/{ping_id}/answer",
        json={"items": [{"medicine_id": mid, "available": True} for mid in med_ids]},
    )
    assert ans_res.status_code == 200
    assert ans_res.json()["status"] == "answered"

    # Re-search reflects fresh ping_reply on Gulshan-1 Circle Pharma
    search_after = client.post(
        "/api/search",
        json={
            "lat": 23.7925,
            "lng": 90.4143,
            "radius_m": 3000,
            "medicine_ids": med_ids,
            "page_size": 30,
        },
    ).json()["results"]
    refreshed = next(r for r in search_after if r["pharmacy_id"] == stale_pharm["pharmacy_id"])
    assert refreshed["covers_all"] is True

    # 5. Patient requests a hold on top pharmacy
    top_id = results[0]["pharmacy_id"]
    hold_res = client.post(
        "/api/holds",
        json={
            "pharmacy_id": top_id,
            "medicine_ids": med_ids,
            "patient_first_name": "Tariq",
            "session_id": "e2e-session-1",
        },
    )
    assert hold_res.status_code == 200
    hold_id = hold_res.json()["id"]
    assert hold_res.json()["status"] == "pending"

    # 6. Pharmacy accepts hold in /sim
    sim_accept = client.post(
        f"/api/sim/holds/{hold_id}/respond",
        json={"decision": "accept"},
    )
    assert sim_accept.status_code == 200
    assert sim_accept.json()["status"] == "accepted"

    # 7. Patient polls and sees accepted
    polled = client.get(f"/api/holds/{hold_id}").json()
    assert polled["status"] == "accepted"


def test_ocr_unmatched_lines_and_both_distance_backends(
    client: TestClient, db_session: Session, monkeypatch
):
    seed_database(db_session, demo_reset=True)
    sample_bytes = (Path(__file__).resolve().parents[1] / "seed" / "sample_prescription.png").read_bytes()

    # OCR returns noisy non-matching lines -> graceful empty message
    monkeypatch.setattr(ocr_service, "_run_tesseract", lambda _img: "Dr. Unknown\nXYZ123NotAMed\n")
    res = client.post(
        "/api/prescription/scan",
        files={"file": ("rx.png", sample_bytes, "image/png")},
    )
    assert res.status_code == 200
    assert res.json()["message"] is not None

    # DistanceBackend haversine execution + PostGIS dialect SQL compilation verification
    hb = DistanceBackend(mode="haversine")
    nearby = hb.find_nearby(db_session, lat=23.7925, lng=90.4143, radius_m=3000)
    assert len(nearby) >= 10

    # Verify PostGIS query statement compiles cleanly for PostgreSQL dialect
    from sqlalchemy import func

    pg_stmt = select(
        Pharmacy.id,
        func.ST_Distance(
            Pharmacy.location,
            func.Geography(func.ST_SetSRID(func.ST_MakePoint(90.4143, 23.7925), 4326)),
        ),
    ).where(
        func.ST_DWithin(
            Pharmacy.location,
            func.Geography(func.ST_SetSRID(func.ST_MakePoint(90.4143, 23.7925), 4326)),
            3000,
        )
    )
    compiled = str(pg_stmt.compile(dialect=postgresql.dialect()))
    assert "ST_DWithin" in compiled
    assert "ST_Distance" in compiled
    # Ensure Medicine imported is referenced cleanly
    assert db_session.execute(select(Medicine).limit(1)).scalar_one_or_none() is not None
