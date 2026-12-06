from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from models import HoldRequest, HoldStatus, Medicine, Pharmacy, StockReport
from seed.import_medicines import import_medicines_from_csv
from seed.seed_data import DEMO_MEDICINE_BRANDS, seed_database


def test_seed_is_idempotent_and_meets_counts(db_session: Session):
    first = seed_database(db_session, demo_reset=False)
    second = seed_database(db_session, demo_reset=False)

    assert first["medicines_total"] >= 75
    assert first["pharmacies_total"] == 20
    assert second["medicines_total"] == first["medicines_total"]
    assert second["medicines_inserted"] == 0
    assert second["pharmacies_total"] == 20

    pharmacies = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().all()
    assert len([p for p in pharmacies if p.is_24h]) == 2

    # Demo medicines all exist
    brands = {
        m.brand_name
        for m in db_session.execute(
            select(Medicine).where(Medicine.brand_name.in_(DEMO_MEDICINE_BRANDS))
        )
        .scalars()
        .all()
    }
    assert brands == set(DEMO_MEDICINE_BRANDS)


def test_demo_reset_clears_transient_and_restores_scenario(db_session: Session):
    seed_database(db_session, demo_reset=False)
    pharm1 = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    assert pharm1 is not None

    db_session.add(
        HoldRequest(
            pharmacy_id=pharm1.id,
            medicine_ids=[1],
            patient_first_name="Demo",
            session_id="sess-reset-test",
            status=HoldStatus.pending,
        )
    )
    db_session.commit()
    assert len(db_session.execute(select(HoldRequest)).scalars().all()) == 1

    seed_database(db_session, demo_reset=True)
    assert len(db_session.execute(select(HoldRequest)).scalars().all()) == 0
    assert len(db_session.execute(select(StockReport)).scalars().all()) > 0


def test_import_medicines_replaces_or_adds_from_custom_csv(db_session: Session, tmp_path: Path):
    custom_csv = tmp_path / "custom_meds.csv"
    custom_csv.write_text(
        "brand_name,generic_name,strength,dosage_form,company,rx_required\n"
        "TestBrand,TestGeneric,250 mg,Tablet,TestCo,true\n",
        encoding="utf-8",
    )
    inserted, updated = import_medicines_from_csv(db_session, custom_csv)
    assert inserted == 1
    assert updated == 0

    inserted2, updated2 = import_medicines_from_csv(db_session, custom_csv)
    assert inserted2 == 0
    assert updated2 == 1
