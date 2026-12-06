import hmac
import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db, is_postgres
from app.limiter import limiter
from models import Medicine, Pharmacy, PharmacyStatus, SearchEvent
from models.types import make_point_value
from services.pharmacy_service import hash_dashboard_token

router = APIRouter(prefix="/api", tags=["join-and-admin"])

DEFAULT_OPENING_HOURS = {
    "mon": "09:00-23:00",
    "tue": "09:00-23:00",
    "wed": "09:00-23:00",
    "thu": "09:00-23:00",
    "fri": "09:00-23:00",
    "sat": "09:00-23:00",
    "sun": "09:00-23:00",
}


class PharmacyJoinRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=3, max_length=300)
    phone: str = Field(..., min_length=6, max_length=40)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lng: float = Field(..., ge=-180.0, le=180.0)
    license_number: str | None = Field(default=None, max_length=80)
    is_24h: bool = False


class PharmacyJoinResponse(BaseModel):
    pharmacy_id: int
    name: str
    status: PharmacyStatus
    message: str


class AdminPharmacyOut(BaseModel):
    id: int
    name: str
    address: str
    phone: str
    lat: float
    lng: float
    license_number: str | None = None
    is_24h: bool
    is_verified: bool
    status: PharmacyStatus
    created_at: datetime


class AdminApproveResponse(BaseModel):
    pharmacy_id: int
    status: PharmacyStatus
    is_verified: bool
    dashboard_token: str
    dashboard_url: str


class InsightRow(BaseModel):
    medicine_id: int
    brand_name: str
    generic_name: str
    strength: str
    area_cell: str
    unavailable_count: int
    total_searches: int


class DemandInsightsResponse(BaseModel):
    days: int
    total_events: int
    items: list[InsightRow]


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    expected = get_settings().admin_token.strip()
    if not expected or not x_admin_token or not hmac.compare_digest(x_admin_token.strip(), expected):
        raise HTTPException(status_code=401, detail="Invalid or missing admin token")


@router.post("/pharmacies/join", response_model=PharmacyJoinResponse)
@limiter.limit("10/minute")
def join_pharmacy(
    request: Request,
    payload: PharmacyJoinRequest,
    db: Session = Depends(get_db),
) -> PharmacyJoinResponse:
    del request
    placeholder_token = secrets.token_urlsafe(32)
    use_pg = is_postgres(db)
    pharm = Pharmacy(
        name=payload.name.strip(),
        address=payload.address.strip(),
        phone=payload.phone.strip(),
        lat=payload.lat,
        lng=payload.lng,
        location=make_point_value(payload.lng, payload.lat, for_postgres=use_pg),
        opening_hours=DEFAULT_OPENING_HOURS,
        is_24h=payload.is_24h,
        license_number=payload.license_number.strip() if payload.license_number else None,
        dashboard_token_hash=hash_dashboard_token(placeholder_token),
        is_verified=False,
        status=PharmacyStatus.pending,
    )
    db.add(pharm)
    db.commit()
    db.refresh(pharm)
    return PharmacyJoinResponse(
        pharmacy_id=pharm.id,
        name=pharm.name,
        status=pharm.status,
        message="Application submitted. An admin will review and issue your dashboard link.",
    )


@router.get("/admin/pharmacies", response_model=list[AdminPharmacyOut])
@limiter.limit("60/minute")
def admin_list_pharmacies(
    request: Request,
    status: PharmacyStatus | None = Query(default=None),
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AdminPharmacyOut]:
    del request
    stmt = select(Pharmacy).order_by(Pharmacy.created_at.desc())
    if status is not None:
        stmt = stmt.where(Pharmacy.status == status)
    rows = db.execute(stmt).scalars().all()
    return [
        AdminPharmacyOut(
            id=p.id,
            name=p.name,
            address=p.address,
            phone=p.phone,
            lat=p.lat,
            lng=p.lng,
            license_number=p.license_number,
            is_24h=p.is_24h,
            is_verified=p.is_verified,
            status=p.status,
            created_at=p.created_at,
        )
        for p in rows
    ]


@router.post("/admin/pharmacies/{pharmacy_id}/approve", response_model=AdminApproveResponse)
@limiter.limit("30/minute")
def admin_approve_pharmacy(
    request: Request,
    pharmacy_id: int,
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminApproveResponse:
    del request
    pharm = db.get(Pharmacy, pharmacy_id)
    if pharm is None:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    raw_token = secrets.token_urlsafe(20)
    pharm.dashboard_token_hash = hash_dashboard_token(raw_token)
    pharm.status = PharmacyStatus.approved
    pharm.is_verified = True
    db.commit()
    db.refresh(pharm)

    return AdminApproveResponse(
        pharmacy_id=pharm.id,
        status=pharm.status,
        is_verified=pharm.is_verified,
        dashboard_token=raw_token,
        dashboard_url=f"/dashboard?token={raw_token}",
    )


@router.post("/admin/pharmacies/{pharmacy_id}/reject", response_model=AdminPharmacyOut)
@limiter.limit("30/minute")
def admin_reject_pharmacy(
    request: Request,
    pharmacy_id: int,
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminPharmacyOut:
    del request
    pharm = db.get(Pharmacy, pharmacy_id)
    if pharm is None:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    pharm.status = PharmacyStatus.rejected
    pharm.is_verified = False
    db.commit()
    db.refresh(pharm)
    return AdminPharmacyOut(
        id=pharm.id,
        name=pharm.name,
        address=pharm.address,
        phone=pharm.phone,
        lat=pharm.lat,
        lng=pharm.lng,
        license_number=pharm.license_number,
        is_24h=pharm.is_24h,
        is_verified=pharm.is_verified,
        status=pharm.status,
        created_at=pharm.created_at,
    )


@router.get("/admin/insights", response_model=DemandInsightsResponse)
@limiter.limit("60/minute")
def admin_demand_insights(
    request: Request,
    days: int = Query(default=7, ge=1, le=30),
    _: None = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DemandInsightsResponse:
    del request
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    events = db.execute(
        select(SearchEvent).where(SearchEvent.created_at >= cutoff)
    ).scalars().all()

    meds = {
        m.id: m for m in db.execute(select(Medicine)).scalars().all()
    }

    counts: dict[tuple[int, str], dict[str, int]] = defaultdict(
        lambda: {"total": 0, "unavailable": 0}
    )
    for ev in events:
        bucket = counts[(ev.medicine_id, ev.area_cell)]
        bucket["total"] += 1
        if not ev.found_any:
            bucket["unavailable"] += 1

    rows: list[InsightRow] = []
    for (med_id, area_cell), stats in counts.items():
        if stats["unavailable"] == 0:
            continue
        med = meds.get(med_id)
        if med is None:
            continue
        rows.append(
            InsightRow(
                medicine_id=med_id,
                brand_name=med.brand_name,
                generic_name=med.generic_name,
                strength=med.strength,
                area_cell=area_cell,
                unavailable_count=stats["unavailable"],
                total_searches=stats["total"],
            )
        )

    rows.sort(key=lambda r: (-r.unavailable_count, -r.total_searches, r.brand_name))
    return DemandInsightsResponse(
        days=days,
        total_events=len(events),
        items=rows[:30],
    )
