import logging

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.limiter import limiter
from models import Medicine, Pharmacy
from seed.seed_data import seed_database


def test_security_headers_and_no_store_on_sensitive_paths(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Permissions-Policy" in res.headers

    # Admin path sets Cache-Control: no-store
    admin_res = client.get("/api/admin/pharmacies")
    assert admin_res.status_code == 401
    assert admin_res.headers.get("Cache-Control") == "no-store"


def test_hold_creation_never_logs_patient_phone(
    client: TestClient, db_session: Session, caplog
):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()
    assert pharm is not None

    secret_phone = "+8801999887766"
    with caplog.at_level(logging.DEBUG):
        res = client.post(
            "/api/holds",
            json={
                "pharmacy_id": pharm.id,
                "medicine_ids": [napa.id],
                "patient_first_name": "Nadia",
                "patient_phone": secret_phone,
                "session_id": "sec-sess-1",
            },
        )
    assert res.status_code == 200
    assert res.headers.get("Cache-Control") == "no-store"
    logs = "\n".join(rec.getMessage() for rec in caplog.records)
    assert secret_phone not in logs


def test_rate_limit_enforced_on_scan_endpoint(client: TestClient):
    was_enabled = limiter.enabled
    limiter.enabled = True
    try:
        # 10/minute limit on /api/prescription/scan -> 11th request must return 429
        statuses = []
        for _ in range(11):
            r = client.post(
                "/api/prescription/scan",
                files={"file": ("bad.jpg", b"invalid", "image/jpeg")},
            )
            statuses.append(r.status_code)
        assert 429 in statuses
    finally:
        limiter.enabled = was_enabled
        limiter.reset()
