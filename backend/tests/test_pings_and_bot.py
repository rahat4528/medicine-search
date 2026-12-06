from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Medicine, Pharmacy
from seed.seed_data import DEMO_MEDICINE_BRANDS, seed_database


def test_verify_now_ping_cooldown_and_sim_reply_updates_ranking(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=True)
    meds = {
        m.brand_name: m
        for m in db_session.execute(
            select(Medicine).where(Medicine.brand_name.in_(DEMO_MEDICINE_BRANDS))
        )
        .scalars()
        .all()
    }
    med_ids = [meds[b].id for b in DEMO_MEDICINE_BRANDS]

    # Pharmacy 4 (Gulshan-1 Circle Pharma) has stale data (31-33 hours old)
    stale_pharm = db_session.execute(
        select(Pharmacy).where(Pharmacy.name == "Gulshan-1 Circle Pharma")
    ).scalar_one()

    ping_res = client.post(
        "/api/pings/verify",
        json={"pharmacy_ids": [stale_pharm.id], "medicine_ids": med_ids},
    )
    assert ping_res.status_code == 200
    body = ping_res.json()
    assert body["pinged_pharmacy_ids"] == [stale_pharm.id]
    assert len(body["ping_ids"]) == 1
    ping_id = body["ping_ids"][0]

    # Second ping within 15 minutes is skipped due to cooldown
    ping_res_2 = client.post(
        "/api/pings/verify",
        json={"pharmacy_ids": [stale_pharm.id], "medicine_ids": med_ids},
    )
    assert ping_res_2.status_code == 200
    assert ping_res_2.json()["pinged_pharmacy_ids"] == []
    assert ping_res_2.json()["skipped_cooldown_ids"] == [stale_pharm.id]

    # Status shows pending
    status_before = client.get(f"/api/pings/status?ping_ids={ping_id}").json()
    assert status_before["all_answered"] is False
    assert status_before["pings"][0]["status"] == "pending"

    # Answer via /sim
    ans = client.post(
        f"/api/sim/pings/{ping_id}/answer",
        json={
            "items": [
                {"medicine_id": mid, "available": True}
                for mid in med_ids
            ]
        },
    )
    assert ans.status_code == 200
    assert ans.json()["status"] == "answered"

    # Status shows answered
    status_after = client.get(f"/api/pings/status?ping_ids={ping_id}").json()
    assert status_after["all_answered"] is True

    # Search now shows Gulshan-1 Circle Pharma with Likely in stock + ping_reply source
    search_after = client.post(
        "/api/search",
        json={
            "lat": 23.7925,
            "lng": 90.4143,
            "radius_m": 3000,
            "medicine_ids": med_ids,
            "page_size": 30,
        },
    ).json()
    circle = next(r for r in search_after["results"] if r["pharmacy_id"] == stale_pharm.id)
    assert circle["covers_all"] is True
    assert all(m["status_code"] == "likely_in_stock" for m in circle["medicines"])
    assert all("ping_reply" in m["sources"] for m in circle["medicines"])


def test_telegram_webhook_start_and_callbacks(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(
        select(Pharmacy).where(Pharmacy.name == "Banani Life Care Pharmacy")
    ).scalar_one()
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()

    # /start demo-pharmacy-2 links chat_id
    link_res = client.post(
        "/api/bot/webhook",
        json={"message": {"text": "/start demo-pharmacy-2", "chat": {"id": 987654321}}},
    )
    assert link_res.status_code == 200
    assert link_res.json()["status"] == "linked"
    db_session.refresh(pharm)
    assert pharm.telegram_chat_id == 987654321

    # Ping + callback answer
    ping = client.post(
        "/api/pings/verify",
        json={"pharmacy_ids": [pharm.id], "medicine_ids": [napa.id]},
    ).json()
    ping_id = ping["ping_ids"][0]
    cb_res = client.post(
        "/api/bot/webhook",
        json={"callback_query": {"data": f"ping:{ping_id}:{napa.id}:yes"}},
    )
    assert cb_res.status_code == 200
    assert cb_res.json()["status"] == "ping_answered"
