import argparse
import csv
import hashlib
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_session_factory, is_postgres
from models import (
    HoldRequest,
    Medicine,
    Pharmacy,
    PharmacyStatus,
    PingRequest,
    SearchEvent,
    StockReport,
    StockSource,
    StockStatus,
)
from models.types import make_point_value
from seed.import_medicines import import_medicines_from_csv

SEED_DIR = Path(__file__).resolve().parent
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DEMO_MEDICINE_BRANDS = ("Napa", "Sergel", "Azithrocin")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def build_opening_hours(hours_type: str, closed_weekday: str | None = None) -> dict[str, str]:
    hours_map = {
        "24h": "00:00-23:59",
        "early": "08:00-18:00",
        "standard": "09:00-23:00",
    }
    default_range = hours_map.get(hours_type, "09:00-23:00")
    schedule = {day: default_range for day in WEEKDAYS}
    if closed_weekday and closed_weekday in schedule:
        schedule[closed_weekday] = "closed"
    return schedule


def _seed_pharmacies(db: Session, csv_path: Path, now: datetime) -> dict[str, Pharmacy]:
    settings = get_settings()
    today_weekday = WEEKDAYS[now.astimezone(settings.tzinfo).weekday()]
    use_pg = is_postgres(db)

    existing = {
        p.name: p for p in db.execute(select(Pharmacy)).scalars().all()
    }
    by_name: dict[str, Pharmacy] = {}

    with csv_path.open("r", encoding="utf-8") as fh:
        lines = (line for line in fh if line.strip() and not line.lstrip().startswith("#"))
        reader = csv.DictReader(lines)
        for idx, row in enumerate(reader, start=1):
            name = row["name"].strip()
            hours_type = row["hours_type"].strip()
            is_24h = row["is_24h"].strip().lower() == "true"
            # Pharmacy #3 is closed today (weekly off-day) so demo always has 1 nearby closed shop
            closed_day = today_weekday if idx == 3 else None
            opening_hours = build_opening_hours(hours_type, closed_weekday=closed_day)
            lat = float(row["lat"])
            lng = float(row["lng"])
            token_hash = hash_token(row["demo_token"].strip())
            loc_val = make_point_value(lng, lat, for_postgres=use_pg)

            pharm = existing.get(name)
            if pharm:
                pharm.address = row["address"].strip()
                pharm.phone = row["phone"].strip()
                pharm.lat = lat
                pharm.lng = lng
                pharm.location = loc_val
                pharm.opening_hours = opening_hours
                pharm.is_24h = is_24h
                pharm.license_number = row["license_number"].strip() or None
                pharm.dashboard_token_hash = token_hash
                pharm.is_verified = row["is_verified"].strip().lower() == "true"
                pharm.status = PharmacyStatus.approved
            else:
                pharm = Pharmacy(
                    name=name,
                    address=row["address"].strip(),
                    phone=row["phone"].strip(),
                    lat=lat,
                    lng=lng,
                    location=loc_val,
                    opening_hours=opening_hours,
                    is_24h=is_24h,
                    license_number=row["license_number"].strip() or None,
                    dashboard_token_hash=token_hash,
                    is_verified=row["is_verified"].strip().lower() == "true",
                    status=PharmacyStatus.approved,
                )
                db.add(pharm)
            by_name[name] = pharm

    db.flush()
    return by_name


def _generate_stock_reports(
    db: Session,
    pharmacies: list[Pharmacy],
    medicines: list[Medicine],
    now: datetime,
) -> int:
    rng = random.Random(42)
    med_by_brand = {m.brand_name: m for m in medicines}
    demo_meds = [med_by_brand[b] for b in DEMO_MEDICINE_BRANDS if b in med_by_brand]
    demo_med_ids = {m.id for m in demo_meds}

    sources = [
        StockSource.owner_dashboard,
        StockSource.ping_reply,
        StockSource.csv_upload,
        StockSource.crowd,
    ]
    age_buckets_minutes = [15, 45, 180, 480, 960, 1680, 2400, 3200]

    reports: list[StockReport] = []

    # General stock across all 20 pharmacies (skipping demo meds & their exact generics on top 4 demo pharmacies,
    # and avoiding accidental 3/3 coverage on non-demo pharmacies so the scripted demo ranking is deterministic)
    top4_ids = {p.id for p in pharmacies[:4]}
    azithro_family_ids = {
        m.id for m in medicines if m.generic_name.lower() == "azithromycin"
    }
    esomep_family_ids = {
        m.id for m in medicines if m.generic_name.lower() == "esomeprazole"
    }
    for p_idx, pharm in enumerate(pharmacies):
        for m_idx, med in enumerate(medicines):
            if pharm.id in top4_ids and med.id in demo_med_ids:
                continue
            # Keep Banani (1), Closed demo (2), and Stale demo (3) clean on Azithromycin alternatives
            if p_idx in {1, 2, 3} and med.id in azithro_family_ids:
                continue
            # Keep non-top-1 pharmacies from accidentally covering all 3 demo generics simultaneously
            if p_idx >= 4 and med.id in azithro_family_ids and p_idx != 4:
                continue
            if p_idx >= 4 and med.id in esomep_family_ids and p_idx % 2 == 0:
                continue
            # Leave ~25% of pairs with no reports to demonstrate "No data"
            if (p_idx + m_idx) % 4 == 0 and rng.random() < 0.7:
                continue

            source = sources[(p_idx + m_idx) % len(sources)]
            age_min = age_buckets_minutes[(p_idx * 3 + m_idx) % len(age_buckets_minutes)]
            jitter = rng.randint(0, 10)
            reported_at = now - timedelta(minutes=age_min + jitter)

            roll = rng.random()
            if roll < 0.65:
                status = StockStatus.in_stock
            elif roll < 0.85:
                status = StockStatus.low
            else:
                status = StockStatus.out_of_stock

            reports.append(
                StockReport(
                    pharmacy_id=pharm.id,
                    medicine_id=med.id,
                    status=status,
                    source=source,
                    reporter_session=f"seed-crowd-{p_idx}" if source == StockSource.crowd else None,
                    reported_at=reported_at,
                )
            )

    # Scripted DEMO SCENARIO for the 3-medicine prescription (Napa 500mg, Sergel 20mg, Azithrocin 500mg)
    if len(pharmacies) >= 5 and len(demo_meds) == 3:
        napa, sergel, azithro = demo_meds
        p1, p2, p3, p4, p5 = pharmacies[0], pharmacies[1], pharmacies[2], pharmacies[3], pharmacies[4]

        # Pharmacy 1 (24h, ~270 m): ALL 3 confirmed fresh (12-18 min ago)
        for offset_min, med in zip((12, 15, 18), (napa, sergel, azithro), strict=True):
            reports.append(
                StockReport(
                    pharmacy_id=p1.id,
                    medicine_id=med.id,
                    status=StockStatus.in_stock,
                    source=StockSource.owner_dashboard,
                    reported_at=now - timedelta(minutes=offset_min),
                )
            )

        # Pharmacy 2 (24h, ~610 m): 2 of 3 in stock fresh, Azithrocin out of stock
        reports.extend(
            [
                StockReport(
                    pharmacy_id=p2.id,
                    medicine_id=napa.id,
                    status=StockStatus.in_stock,
                    source=StockSource.ping_reply,
                    reported_at=now - timedelta(minutes=22),
                ),
                StockReport(
                    pharmacy_id=p2.id,
                    medicine_id=sergel.id,
                    status=StockStatus.in_stock,
                    source=StockSource.owner_dashboard,
                    reported_at=now - timedelta(minutes=28),
                ),
                StockReport(
                    pharmacy_id=p2.id,
                    medicine_id=azithro.id,
                    status=StockStatus.out_of_stock,
                    source=StockSource.owner_dashboard,
                    reported_at=now - timedelta(minutes=25),
                ),
            ]
        )

        # Pharmacy 3 (~295 m, CLOSED today): has 2 of 3 in stock so "Closed" badge stands out
        reports.extend(
            [
                StockReport(
                    pharmacy_id=p3.id,
                    medicine_id=napa.id,
                    status=StockStatus.in_stock,
                    source=StockSource.csv_upload,
                    reported_at=now - timedelta(hours=3),
                ),
                StockReport(
                    pharmacy_id=p3.id,
                    medicine_id=sergel.id,
                    status=StockStatus.in_stock,
                    source=StockSource.csv_upload,
                    reported_at=now - timedelta(hours=3),
                ),
            ]
        )

        # Pharmacy 4 (~1.3 km, open standard hours): STALE data (~32 hours old) -> ideal for Verify Now
        for offset_hr, med in zip((31, 32, 33), (napa, sergel, azithro), strict=True):
            reports.append(
                StockReport(
                    pharmacy_id=p4.id,
                    medicine_id=med.id,
                    status=StockStatus.in_stock,
                    source=StockSource.crowd,
                    reporter_session="seed-stale-visitor",
                    reported_at=now - timedelta(hours=offset_hr),
                )
            )

        # Pharmacy 5 (~1.3 km): has Azithrocin fresh so split option works even if P1 is excluded
        reports.append(
            StockReport(
                pharmacy_id=p5.id,
                medicine_id=azithro.id,
                status=StockStatus.in_stock,
                source=StockSource.owner_dashboard,
                reported_at=now - timedelta(minutes=40),
            )
        )

    db.add_all(reports)
    db.commit()
    return len(reports)


def seed_database(db: Session, *, demo_reset: bool = False, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(timezone.utc)

    # 1. Upsert medicines
    inserted_meds, updated_meds = import_medicines_from_csv(db, SEED_DIR / "medicines.csv")
    medicines = list(db.execute(select(Medicine).order_by(Medicine.id)).scalars().all())

    # 2. Upsert pharmacies
    _seed_pharmacies(db, SEED_DIR / "pharmacies.csv", now)
    pharmacies = list(db.execute(select(Pharmacy).order_by(Pharmacy.id)).scalars().all())

    # 3. Reset transient state deterministically (always refresh stock reports on seed/demo-reset)
    db.execute(delete(StockReport))
    if demo_reset:
        db.execute(delete(HoldRequest))
        db.execute(delete(PingRequest))
        db.execute(delete(SearchEvent))
    db.commit()

    report_count = _generate_stock_reports(db, pharmacies, medicines, now)

    return {
        "medicines_total": len(medicines),
        "medicines_inserted": inserted_meds,
        "medicines_updated": updated_meds,
        "pharmacies_total": len(pharmacies),
        "stock_reports_created": report_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Medicine Search database")
    parser.add_argument(
        "--demo-reset",
        action="store_true",
        help="Reset transient holds/pings/search_events and restore scripted demo state",
    )
    args = parser.parse_args()

    session_factory = get_session_factory()
    with session_factory() as db:
        summary = seed_database(db, demo_reset=args.demo_reset)
        print(f"Seed complete (demo_reset={args.demo_reset}): {summary}")


if __name__ == "__main__":
    main()
