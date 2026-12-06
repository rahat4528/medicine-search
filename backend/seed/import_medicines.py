import csv
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_session_factory
from models import Medicine


def _parse_bool(raw: str | None) -> bool:
    return (raw or "").strip().lower() in {"1", "true", "yes", "y"}


def import_medicines_from_csv(db: Session, csv_path: Path) -> tuple[int, int]:
    """Upsert medicines from a CSV file (brand_name, generic_name, strength, dosage_form, company, rx_required).

    Returns (inserted_count, updated_count).
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    existing_rows = db.execute(select(Medicine)).scalars().all()
    by_key = {
        (
            m.brand_name.strip().lower(),
            m.generic_name.strip().lower(),
            m.strength.strip().lower(),
            m.dosage_form.strip().lower(),
        ): m
        for m in existing_rows
    }

    inserted = 0
    updated = 0

    with csv_path.open("r", encoding="utf-8") as fh:
        lines = (line for line in fh if line.strip() and not line.lstrip().startswith("#"))
        reader = csv.DictReader(lines)
        for row in reader:
            brand = (row.get("brand_name") or "").strip()
            generic = (row.get("generic_name") or "").strip()
            strength = (row.get("strength") or "").strip()
            form = (row.get("dosage_form") or "").strip()
            company = (row.get("company") or "").strip()
            rx_required = _parse_bool(row.get("rx_required"))

            if not brand or not generic:
                continue

            key = (brand.lower(), generic.lower(), strength.lower(), form.lower())
            searchable = Medicine.build_searchable_text(brand, generic, strength, form, company)

            existing = by_key.get(key)
            if existing:
                existing.company = company
                existing.rx_required = rx_required
                existing.searchable_text = searchable
                updated += 1
            else:
                med = Medicine(
                    brand_name=brand,
                    generic_name=generic,
                    strength=strength,
                    dosage_form=form,
                    company=company,
                    rx_required=rx_required,
                    searchable_text=searchable,
                )
                db.add(med)
                by_key[key] = med
                inserted += 1

    db.commit()
    return inserted, updated


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m seed.import_medicines <path/to/medicines.csv>")
        sys.exit(1)

    csv_path = Path(sys.argv[1])
    session_factory = get_session_factory()
    with session_factory() as db:
        inserted, updated = import_medicines_from_csv(db, csv_path)
        print(f"Imported medicines from {csv_path}: {inserted} inserted, {updated} updated.")


if __name__ == "__main__":
    main()
