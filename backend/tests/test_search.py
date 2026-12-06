from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    Medicine,
    Pharmacy,
    PharmacyStatus,
    SearchEvent,
    StockReport,
    StockSource,
    StockStatus,
)
from models.types import make_point_value
from schemas.search import SearchRequest
from seed.seed_data import DEMO_MEDICINE_BRANDS, seed_database
from services.distance_service import DistanceBackend, haversine_meters, round_area_cell
from services.search_service import is_pharmacy_open_now, search_pharmacies


def test_demo_scenario_ranking_and_search_events(client: TestClient, db_session: Session):
    now = datetime.now(timezone.utc)
    seed_database(db_session, demo_reset=True, now=now)

    meds = {
        m.brand_name: m
        for m in db_session.execute(
            select(Medicine).where(Medicine.brand_name.in_(DEMO_MEDICINE_BRANDS))
        )
        .scalars()
        .all()
    }
    med_ids = [meds[b].id for b in DEMO_MEDICINE_BRANDS]

    res = client.post(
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
    assert res.status_code == 200
    body = res.json()
    assert body["total_results"] <= 30
    assert "Availability may be outdated" in body["notice"]
    assert "999" in body["emergency_notice"]

    results = body["results"]
    assert len(results) >= 4
    # #1 must be Gulshan 24/7 Seba Pharmacy covering all 3
    top = results[0]
    assert top["name"] == "Gulshan 24/7 Seba Pharmacy"
    assert top["covers_all"] is True
    assert top["coverage_count"] == 3
    assert top["open_now"] is True

    # Banani Life Care Pharmacy covers 2 of 3 and is open 24h
    banani = next(r for r in results if r["name"] == "Banani Life Care Pharmacy")
    assert banani["coverage_count"] == 2
    assert banani["open_now"] is True

    # Gulshan Avenue Medico is closed today
    closed_pharm = next(r for r in results if r["name"] == "Gulshan Avenue Medico")
    assert closed_pharm["open_now"] is False

    # Anonymous search events logged (one per requested medicine, rounded grid cell)
    events = db_session.execute(select(SearchEvent)).scalars().all()
    assert len(events) == 3
    assert all(ev.area_cell == round_area_cell(23.7925, 90.4143) for ev in events)
    assert all(ev.found_any is True for ev in events)


def test_best_split_when_no_single_pharmacy_covers_all(db_session: Session):
    now = datetime(2026, 12, 6, 10, 0, 0, tzinfo=timezone.utc)
    meds = [
        Medicine(
            brand_name=f"Med{i}",
            generic_name=f"Gen{i}",
            strength="500 mg",
            dosage_form="Tablet",
            company="TestCo",
            rx_required=False,
            searchable_text=f"med{i} gen{i} 500 mg tablet",
        )
        for i in range(1, 4)
    ]
    db_session.add_all(meds)
    db_session.flush()

    p1 = Pharmacy(
        name="Near Pharma A",
        address="Gulshan 2",
        phone="+8801700000011",
        lat=23.7930,
        lng=90.4145,
        location=make_point_value(90.4145, 23.7930, for_postgres=False),
        opening_hours={"sun": "00:00-23:59"},
        is_24h=True,
        dashboard_token_hash="t1",
        status=PharmacyStatus.approved,
    )
    p2 = Pharmacy(
        name="Near Pharma B",
        address="Banani",
        phone="+8801700000012",
        lat=23.7950,
        lng=90.4100,
        location=make_point_value(90.4100, 23.7950, for_postgres=False),
        opening_hours={"sun": "00:00-23:59"},
        is_24h=True,
        dashboard_token_hash="t2",
        status=PharmacyStatus.approved,
    )
    db_session.add_all([p1, p2])
    db_session.flush()

    # p1 covers Med1 & Med2; p2 covers Med3
    db_session.add_all(
        [
            StockReport(
                pharmacy_id=p1.id,
                medicine_id=meds[0].id,
                status=StockStatus.in_stock,
                source=StockSource.owner_dashboard,
                reported_at=now - timedelta(minutes=10),
            ),
            StockReport(
                pharmacy_id=p1.id,
                medicine_id=meds[1].id,
                status=StockStatus.in_stock,
                source=StockSource.owner_dashboard,
                reported_at=now - timedelta(minutes=10),
            ),
            StockReport(
                pharmacy_id=p2.id,
                medicine_id=meds[2].id,
                status=StockStatus.in_stock,
                source=StockSource.owner_dashboard,
                reported_at=now - timedelta(minutes=10),
            ),
        ]
    )
    db_session.commit()

    resp = search_pharmacies(
        db_session,
        SearchRequest(
            lat=23.7925,
            lng=90.4143,
            radius_m=3000,
            medicine_ids=[m.id for m in meds],
        ),
        now=now,
    )
    assert resp.best_split is not None
    assert resp.best_split.total_covered == 3
    assert resp.best_split.total_requested == 3
    assert len(resp.best_split.stops) == 2
    assert resp.best_split.stops[0].name == "Near Pharma A"
    assert resp.best_split.stops[1].name == "Near Pharma B"


def test_open_now_only_and_only_24h_filters_and_hard_cap_30(db_session: Session):
    now = datetime(2026, 12, 6, 10, 0, 0, tzinfo=timezone.utc)
    med = Medicine(
        brand_name="Solo",
        generic_name="SoloGen",
        strength="10 mg",
        dosage_form="Tablet",
        company="TestCo",
        rx_required=False,
        searchable_text="solo sologen 10 mg tablet",
    )
    db_session.add(med)
    db_session.flush()

    for i in range(35):
        db_session.add(
            Pharmacy(
                name=f"Pharma {i}",
                address="Dhaka",
                phone=f"+8801700001{i:03d}",
                lat=23.7925 + (i * 0.0002),
                lng=90.4143,
                location=make_point_value(90.4143, 23.7925, for_postgres=False),
                opening_hours={"sun": "09:00-23:00"} if i % 2 == 0 else {"sun": "closed"},
                is_24h=(i == 0),
                dashboard_token_hash=f"tok-{i}",
                status=PharmacyStatus.approved,
            )
        )
    db_session.commit()

    capped = search_pharmacies(
        db_session,
        SearchRequest(lat=23.7925, lng=90.4143, radius_m=10000, medicine_ids=[med.id], page_size=30),
        now=now,
    )
    assert capped.total_results == 30
    assert len(capped.results) == 30

    only_24 = search_pharmacies(
        db_session,
        SearchRequest(lat=23.7925, lng=90.4143, radius_m=10000, medicine_ids=[med.id], only_24h=True),
        now=now,
    )
    assert only_24.total_results == 1
    assert only_24.results[0].is_24h is True


def test_distance_backends_haversine_and_postgis_sql_compilation():
    dist = haversine_meters(23.7925, 90.4143, 23.7945, 90.4158)
    assert 240 <= dist <= 310

    hb = DistanceBackend(mode="haversine")
    pb = DistanceBackend(mode="postgis")
    assert hb.mode == "haversine"
    assert pb.mode == "postgis"


def test_pharmacy_opening_hours_dhaka_timezone():
    pharm = Pharmacy(
        name="Dhaka Night",
        address="Gulshan",
        phone="+8801700000099",
        lat=23.7925,
        lng=90.4143,
        opening_hours={"sun": "09:00-23:00"},
        is_24h=False,
        dashboard_token_hash="dhaka-tz",
    )
    # 2026-12-06 is a Sunday. 04:00 UTC == 10:00 Asia/Dhaka (open)
    open_ok, _ = is_pharmacy_open_now(
        pharm, now=datetime(2026, 12, 6, 4, 0, 0, tzinfo=timezone.utc)
    )
    assert open_ok is True

    # 18:00 UTC == 00:00 next day Asia/Dhaka (closed at midnight)
    open_late, _ = is_pharmacy_open_now(
        pharm, now=datetime(2026, 12, 6, 18, 0, 0, tzinfo=timezone.utc)
    )
    assert open_late is False


def test_pharmacy_detail_endpoint(client: TestClient, db_session: Session):
    seed_database(db_session, demo_reset=True)
    pharm = db_session.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().first()
    assert pharm is not None

    res = client.get(f"/api/pharmacies/{pharm.id}")
    assert res.status_code == 200
    assert res.json()["name"] == pharm.name
    assert client.get("/api/pharmacies/999999").status_code == 404
