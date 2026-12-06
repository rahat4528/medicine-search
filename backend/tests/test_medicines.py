from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Medicine
from seed.seed_data import seed_database
from services.medicine_service import alternatives, normalize, suggest_medicines


def test_suggest_prefix_and_generic_and_bangla(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=False)

    res = client.get("/api/medicines/suggest?q=Nap")
    assert res.status_code == 200
    brands = [item["brand_name"] for item in res.json()["items"]]
    assert "Napa" in brands

    # Generic search
    res_gen = client.get("/api/medicines/suggest?q=Paracetamol")
    assert res_gen.status_code == 200
    assert len(res_gen.json()["items"]) >= 3
    assert all("Paracetamol" in item["generic_name"] for item in res_gen.json()["items"])

    # Bangla script search
    res_bn = client.get("/api/medicines/suggest?q=নাপা")
    assert res_bn.status_code == 200
    assert any(item["brand_name"] == "Napa" for item in res_bn.json()["items"])


def test_normalize_typos_strengths_and_forms(db_session: Session):
    seed_database(db_session, demo_reset=False)

    # Typo + 0.5g strength equivalence + tab alias
    c1 = normalize("1. Tab. Nappa 0.5g 1+0+1", db_session)
    assert len(c1) > 0
    assert c1[0][0].brand_name == "Napa"
    assert c1[0][0].strength == "500 mg"
    assert c1[0][1] >= 80.0

    # Typo on capsule
    c2 = normalize("Cap. Sergl 20mg", db_session)
    assert len(c2) > 0
    assert c2[0][0].brand_name == "Sergel"
    assert c2[0][0].dosage_form == "Capsule"

    # Typo on antibiotic
    c3 = normalize("Azithrocn 500 mg tab", db_session)
    assert len(c3) > 0
    assert c3[0][0].brand_name == "Azithrocin"

    # Syrup vs Tablet disambiguation
    c4 = normalize("Napa syp 120mg/5ml", db_session)
    assert len(c4) > 0
    assert c4[0][0].brand_name == "Napa Syrup"


def test_alternatives_exact_same_generic_strength_and_form_only(
    client: TestClient, db_session: Session
):
    seed_database(db_session, demo_reset=False)
    napa = db_session.execute(
        select(Medicine).where(Medicine.brand_name == "Napa", Medicine.strength == "500 mg")
    ).scalar_one()

    target, alts = alternatives(napa.id, db_session)
    assert target is not None
    alt_brands = {a.brand_name for a in alts}
    assert {"Ace", "Fast", "Renova", "Tamen"}.issubset(alt_brands)
    # Different strengths/forms must NEVER appear
    assert "Napa Extend" not in alt_brands
    assert "Napa Syrup" not in alt_brands
    assert "Napa Extra" not in alt_brands
    assert "Napa" not in alt_brands

    res = client.get(f"/api/medicines/{napa.id}/alternatives")
    assert res.status_code == 200
    body = res.json()
    assert "Ask the pharmacist to confirm" in body["disclaimer"]
    assert len(body["alternatives"]) >= 4


def test_suggest_top_10_limit(db_session: Session):
    seed_database(db_session, demo_reset=False)
    items = suggest_medicines("", db_session, limit=10)
    assert len(items) == 10
