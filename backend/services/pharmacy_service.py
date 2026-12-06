import csv
import hashlib
import hmac
import io
import re
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import (
    HoldRequest,
    HoldStatus,
    Medicine,
    Pharmacy,
    PharmacyStatus,
    PingRequest,
    PingStatus,
    StockReport,
    StockSource,
    StockStatus,
)
from schemas.pharmacy import (
    BulkCsvResponse,
    CsvMatchedRow,
    CsvUnmatchedRow,
    DashboardHoldItem,
    DashboardMedicineRow,
    DashboardPingItem,
    PharmacyDashboardOut,
)
from services.confidence_service import CONFIDENCE_WINDOW_HOURS, format_freshness_label
from services.medicine_service import normalize, normalize_strength_token

MAX_CSV_ROWS = 5000
VALID_DAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
HOURS_VALUE_RE = re.compile(r"^(closed|\d{2}:\d{2}-\d{2}:\d{2})$", re.IGNORECASE)

CSV_STATUS_ALIASES: dict[str, StockStatus] = {
    "in_stock": StockStatus.in_stock,
    "in stock": StockStatus.in_stock,
    "instock": StockStatus.in_stock,
    "available": StockStatus.in_stock,
    "yes": StockStatus.in_stock,
    "1": StockStatus.in_stock,
    "low": StockStatus.low,
    "low_stock": StockStatus.low,
    "few": StockStatus.low,
    "out_of_stock": StockStatus.out_of_stock,
    "out of stock": StockStatus.out_of_stock,
    "outofstock": StockStatus.out_of_stock,
    "out": StockStatus.out_of_stock,
    "unavailable": StockStatus.out_of_stock,
    "no": StockStatus.out_of_stock,
    "0": StockStatus.out_of_stock,
}


def hash_dashboard_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def authenticate_pharmacy_token(db: Session, raw_token: str | None) -> Pharmacy:
    """Validate magic-link dashboard token in constant time across hashed tokens."""
    if not raw_token or not raw_token.strip():
        raise HTTPException(status_code=401, detail="Missing pharmacy dashboard token")

    candidate_hash = hash_dashboard_token(raw_token.strip())
    pharmacies = db.execute(select(Pharmacy)).scalars().all()
    matched: Pharmacy | None = None
    for pharm in pharmacies:
        if hmac.compare_digest(pharm.dashboard_token_hash, candidate_hash):
            matched = pharm

    if matched is None:
        raise HTTPException(status_code=401, detail="Invalid pharmacy dashboard token")
    if matched.status != PharmacyStatus.approved:
        raise HTTPException(status_code=403, detail="Pharmacy account is not approved yet")
    return matched


def get_pharmacy_dashboard(
    db: Session,
    pharmacy: Pharmacy,
    *,
    query: str = "",
    now: datetime | None = None,
) -> PharmacyDashboardOut:
    ref_now = now or datetime.now(timezone.utc)
    meds_stmt = select(Medicine).order_by(Medicine.brand_name)
    if query.strip():
        like = f"%{query.strip().lower()}%"
        meds_stmt = meds_stmt.where(Medicine.searchable_text.ilike(like))
    medicines = list(db.execute(meds_stmt.limit(120)).scalars().all())

    cutoff = ref_now - timedelta(hours=CONFIDENCE_WINDOW_HOURS)
    latest_reports = db.execute(
        select(StockReport)
        .where(
            StockReport.pharmacy_id == pharmacy.id,
            StockReport.reported_at >= cutoff,
        )
        .order_by(StockReport.reported_at.asc())
    ).scalars().all()

    latest_by_med: dict[int, StockReport] = {}
    for rep in latest_reports:
        latest_by_med[rep.medicine_id] = rep

    rows: list[DashboardMedicineRow] = []
    for med in medicines:
        rep = latest_by_med.get(med.id)
        rows.append(
            DashboardMedicineRow(
                medicine_id=med.id,
                brand_name=med.brand_name,
                generic_name=med.generic_name,
                strength=med.strength,
                dosage_form=med.dosage_form,
                rx_required=med.rx_required,
                latest_status=rep.status if rep else None,
                last_confirmed_at=rep.reported_at if rep else None,
                freshness_label=format_freshness_label(rep.reported_at if rep else None, ref_now),
            )
        )

    # Load medicine name lookup for pending holds and pings
    all_med_names = {
        m.id: f"{m.brand_name} {m.strength}"
        for m in db.execute(select(Medicine)).scalars().all()
    }

    pending_holds = db.execute(
        select(HoldRequest)
        .where(
            HoldRequest.pharmacy_id == pharmacy.id,
            HoldRequest.status == HoldStatus.pending,
        )
        .order_by(HoldRequest.created_at.desc())
    ).scalars().all()

    pending_pings = db.execute(
        select(PingRequest)
        .where(
            PingRequest.pharmacy_id == pharmacy.id,
            PingRequest.status == PingStatus.pending,
        )
        .order_by(PingRequest.created_at.desc())
    ).scalars().all()

    return PharmacyDashboardOut(
        pharmacy_id=pharmacy.id,
        name=pharmacy.name,
        address=pharmacy.address,
        phone=pharmacy.phone,
        is_24h=pharmacy.is_24h,
        is_verified=pharmacy.is_verified,
        opening_hours=pharmacy.opening_hours or {},
        medicines=rows,
        pending_holds=[
            DashboardHoldItem(
                id=h.id,
                medicine_ids=h.medicine_ids,
                medicine_names=[all_med_names.get(mid, f"#{mid}") for mid in h.medicine_ids],
                patient_first_name=h.patient_first_name,
                patient_phone=h.patient_phone,
                status=h.status,
                created_at=h.created_at,
                expires_at=h.expires_at,
            )
            for h in pending_holds
        ],
        pending_pings=[
            DashboardPingItem(
                id=p.id,
                medicine_ids=p.medicine_ids,
                medicine_names=[all_med_names.get(mid, f"#{mid}") for mid in p.medicine_ids],
                status=p.status,
                created_at=p.created_at,
            )
            for p in pending_pings
        ],
    )


def update_pharmacy_stock(
    db: Session,
    pharmacy: Pharmacy,
    *,
    medicine_id: int,
    status: StockStatus,
    source: StockSource = StockSource.owner_dashboard,
    now: datetime | None = None,
) -> StockReport:
    med = db.get(Medicine, medicine_id)
    if med is None:
        raise HTTPException(status_code=404, detail="Medicine not found")

    report = StockReport(
        pharmacy_id=pharmacy.id,
        medicine_id=medicine_id,
        status=status,
        source=source,
        reported_at=now or datetime.now(timezone.utc),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def update_pharmacy_hours(
    db: Session,
    pharmacy: Pharmacy,
    *,
    is_24h: bool,
    opening_hours: dict[str, str],
) -> Pharmacy:
    cleaned: dict[str, str] = dict(pharmacy.opening_hours or {})
    for day, val in opening_hours.items():
        day_k = day.strip().lower()
        if day_k not in VALID_DAYS:
            raise HTTPException(status_code=400, detail=f"Invalid weekday key: {day}")
        val_clean = val.strip().lower()
        if not HOURS_VALUE_RE.match(val_clean):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid hours format for {day_k}: expected HH:MM-HH:MM or closed",
            )
        cleaned[day_k] = val_clean

    pharmacy.is_24h = is_24h
    pharmacy.opening_hours = cleaned
    db.commit()
    db.refresh(pharmacy)
    return pharmacy


def process_bulk_csv(
    db: Session,
    pharmacy: Pharmacy,
    *,
    csv_bytes: bytes,
    apply: bool = False,
    now: datetime | None = None,
) -> BulkCsvResponse:
    try:
        text_data = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV file must be UTF-8 encoded") from exc

    lines = [line for line in text_data.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    if not lines:
        raise HTTPException(status_code=400, detail="CSV file is empty")

    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV header row is missing")

    rows = list(reader)
    if len(rows) > MAX_CSV_ROWS:
        raise HTTPException(
            status_code=400,
            detail=f"CSV exceeds maximum allowed limit of {MAX_CSV_ROWS} rows",
        )

    all_meds = list(db.execute(select(Medicine)).scalars().all())
    exact_lookup: dict[tuple[str, str], Medicine] = {}
    for m in all_meds:
        _, norm_s = normalize_strength_token(m.strength)
        s_key = (norm_s or m.strength).strip().lower()
        exact_lookup[(m.brand_name.strip().lower(), s_key)] = m
        exact_lookup.setdefault((m.generic_name.strip().lower(), s_key), m)

    matched: list[CsvMatchedRow] = []
    unmatched: list[CsvUnmatchedRow] = []
    reports_to_create: list[StockReport] = []
    ref_now = now or datetime.now(timezone.utc)

    for idx, row in enumerate(rows, start=1):
        norm_row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        raw_name = (
            norm_row.get("brand")
            or norm_row.get("brand_name")
            or norm_row.get("generic")
            or norm_row.get("generic_name")
            or norm_row.get("medicine")
            or ""
        )
        raw_strength = norm_row.get("strength") or ""
        raw_status = norm_row.get("status") or ""

        parsed_status = CSV_STATUS_ALIASES.get(raw_status.lower())
        if parsed_status is None:
            unmatched.append(
                CsvUnmatchedRow(
                    row_number=idx,
                    raw_medicine=raw_name,
                    raw_strength=raw_strength,
                    raw_status=raw_status,
                    reason="Invalid status (expected in_stock, low, or out_of_stock)",
                )
            )
            continue

        if not raw_name:
            unmatched.append(
                CsvUnmatchedRow(
                    row_number=idx,
                    raw_medicine=raw_name,
                    raw_strength=raw_strength,
                    raw_status=raw_status,
                    reason="Missing brand or generic name",
                )
            )
            continue

        _, norm_s = normalize_strength_token(raw_strength)
        s_key = (norm_s or raw_strength).strip().lower()
        med = exact_lookup.get((raw_name.lower(), s_key))
        if med is None:
            candidates = normalize(f"{raw_name} {raw_strength}".strip(), db, limit=1, min_score=72.0)
            if candidates:
                med = candidates[0][0]

        if med is None:
            unmatched.append(
                CsvUnmatchedRow(
                    row_number=idx,
                    raw_medicine=raw_name,
                    raw_strength=raw_strength,
                    raw_status=raw_status,
                    reason="No matching medicine found in catalog",
                )
            )
            continue

        matched.append(
            CsvMatchedRow(
                row_number=idx,
                raw_medicine=raw_name,
                raw_strength=raw_strength,
                parsed_status=parsed_status,
                medicine_id=med.id,
                matched_brand=med.brand_name,
                matched_generic=med.generic_name,
                matched_strength=med.strength,
            )
        )
        if apply:
            reports_to_create.append(
                StockReport(
                    pharmacy_id=pharmacy.id,
                    medicine_id=med.id,
                    status=parsed_status,
                    source=StockSource.csv_upload,
                    reported_at=ref_now,
                )
            )

    applied_count = 0
    if apply and reports_to_create:
        db.add_all(reports_to_create)
        db.commit()
        applied_count = len(reports_to_create)

    return BulkCsvResponse(
        total_rows=len(rows),
        applied=apply,
        applied_count=applied_count,
        matched=matched,
        unmatched=unmatched,
    )
