from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import HoldRequest, HoldStatus, Medicine, Pharmacy
from seed.seed_data import seed_database
from services.hold_service import get_hold, run_hold_maintenance


def test_hold_create_accept_in_sim_and_poll(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()
    assert pharm is not None

    create_res = client.post(
        "/api/holds",
        json={
            "pharmacy_id": pharm.id,
            "medicine_ids": [napa.id],
            "patient_first_name": "Rahim",
            "patient_phone": "+8801700009999",
            "session_id": "patient-sess-1",
        },
    )
    assert create_res.status_code == 200
    hold = create_res.json()
    assert hold["status"] == "pending"
    assert hold["has_phone"] is True
    assert "Request to hold. The pharmacy will confirm." in hold["notice"]

    # Simulator sees pending hold
    inbox = client.get(f"/api/sim/inbox?pharmacy_id={pharm.id}").json()
    assert any(h["id"] == hold["id"] for h in inbox["pending_holds"])

    # Pharmacy accepts via /sim
    acc = client.post(
        f"/api/sim/holds/{hold['id']}/respond",
        json={"decision": "accept"},
    )
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    # Patient polls and sees accepted
    polled = client.get(f"/api/holds/{hold['id']}").json()
    assert polled["status"] == "accepted"


def test_hold_cancel_and_decline_and_auth(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()
    assert pharm is not None

    h1 = client.post(
        "/api/holds",
        json={
            "pharmacy_id": pharm.id,
            "medicine_ids": [napa.id],
            "patient_first_name": "Karim",
            "session_id": "sess-owner",
        },
    ).json()

    # Wrong session cannot cancel
    assert (
        client.post(f"/api/holds/{h1['id']}/cancel", json={"session_id": "other"}).status_code
        == 403
    )

    # Owner cancels
    cancelled = client.post(
        f"/api/holds/{h1['id']}/cancel", json={"session_id": "sess-owner"}
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Cannot respond after cancelled
    assert (
        client.post(f"/api/sim/holds/{h1['id']}/respond", json={"decision": "accept"}).status_code
        == 409
    )


def test_hold_expiry_and_24h_phone_cleanup(db_session: Session):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()
    assert pharm is not None

    t0 = datetime(2026, 12, 6, 10, 0, 0, tzinfo=timezone.utc)
    hold = HoldRequest(
        pharmacy_id=pharm.id,
        medicine_ids=[napa.id],
        patient_first_name="Amina",
        patient_phone="+8801700008888",
        session_id="sess-exp",
        status=HoldStatus.pending,
        created_at=t0,
        expires_at=t0 + timedelta(minutes=30),
    )
    db_session.add(hold)
    db_session.commit()

    # After 31 min -> transitions to expired
    after_31m = get_hold(db_session, hold.id, now=t0 + timedelta(minutes=31))
    assert after_31m.status == HoldStatus.expired
    assert after_31m.has_phone is True

    # Before 24h after close -> phone retained
    m1 = run_hold_maintenance(db_session, now=t0 + timedelta(hours=20))
    assert m1["purged_phones"] == 0

    # After 24h+ after close -> patient_phone deleted
    m2 = run_hold_maintenance(db_session, now=t0 + timedelta(hours=25))
    assert m2["purged_phones"] == 1
    db_session.refresh(hold)
    assert hold.patient_phone is None
