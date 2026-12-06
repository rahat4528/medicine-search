from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from models import (
    HoldRequest,
    HoldStatus,
    Medicine,
    Pharmacy,
    PharmacyStatus,
    PingRequest,
    PingStatus,
)
from schemas.hold import HoldOut, HoldRespondRequest
from schemas.pharmacy import DashboardHoldItem, DashboardPingItem, PingAnswerRequest
from services.hold_service import respond_to_hold, run_hold_maintenance
from services.ping_service import PingStatusItem, answer_ping

router = APIRouter(prefix="/api/sim", tags=["simulator"])


class SimPharmacySummary(BaseModel):
    id: int
    name: str
    address: str
    is_24h: bool
    pending_holds_count: int
    pending_pings_count: int


class SimInboxResponse(BaseModel):
    pharmacy_id: int
    pharmacy_name: str
    pending_holds: list[DashboardHoldItem]
    recent_holds: list[DashboardHoldItem]
    pending_pings: list[DashboardPingItem]


@router.get("/pharmacies", response_model=list[SimPharmacySummary])
@limiter.limit("60/minute")
def list_sim_pharmacies(
    request: Request,
    db: Session = Depends(get_db),
) -> list[SimPharmacySummary]:
    del request
    run_hold_maintenance(db, now=datetime.now(timezone.utc))

    pharmacies = db.execute(
        select(Pharmacy)
        .where(Pharmacy.status == PharmacyStatus.approved)
        .order_by(Pharmacy.id)
    ).scalars().all()
    holds = db.execute(
        select(HoldRequest).where(HoldRequest.status == HoldStatus.pending)
    ).scalars().all()
    pings = db.execute(
        select(PingRequest).where(PingRequest.status == PingStatus.pending)
    ).scalars().all()

    hold_counts: dict[int, int] = {}
    for h in holds:
        hold_counts[h.pharmacy_id] = hold_counts.get(h.pharmacy_id, 0) + 1
    ping_counts: dict[int, int] = {}
    for p in pings:
        ping_counts[p.pharmacy_id] = ping_counts.get(p.pharmacy_id, 0) + 1

    return [
        SimPharmacySummary(
            id=ph.id,
            name=ph.name,
            address=ph.address,
            is_24h=ph.is_24h,
            pending_holds_count=hold_counts.get(ph.id, 0),
            pending_pings_count=ping_counts.get(ph.id, 0),
        )
        for ph in pharmacies
    ]


@router.get("/inbox", response_model=SimInboxResponse)
@limiter.limit("90/minute")
def get_sim_inbox(
    request: Request,
    pharmacy_id: int = Query(..., ge=1),
    db: Session = Depends(get_db),
) -> SimInboxResponse:
    del request
    run_hold_maintenance(db, now=datetime.now(timezone.utc))

    pharm = db.get(Pharmacy, pharmacy_id)
    if pharm is None or pharm.status != PharmacyStatus.approved:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    med_names = {
        m.id: f"{m.brand_name} {m.strength}"
        for m in db.execute(select(Medicine)).scalars().all()
    }

    all_holds = db.execute(
        select(HoldRequest)
        .where(HoldRequest.pharmacy_id == pharmacy_id)
        .order_by(HoldRequest.created_at.desc())
        .limit(20)
    ).scalars().all()

    pending_pings = db.execute(
        select(PingRequest)
        .where(PingRequest.pharmacy_id == pharmacy_id, PingRequest.status == PingStatus.pending)
        .order_by(PingRequest.created_at.desc())
    ).scalars().all()

    def _hold_item(h: HoldRequest) -> DashboardHoldItem:
        return DashboardHoldItem(
            id=h.id,
            medicine_ids=h.medicine_ids,
            medicine_names=[med_names.get(mid, f"#{mid}") for mid in h.medicine_ids],
            patient_first_name=h.patient_first_name,
            patient_phone=h.patient_phone,
            status=h.status,
            created_at=h.created_at,
            expires_at=h.expires_at,
        )

    pending = [_hold_item(h) for h in all_holds if h.status == HoldStatus.pending]
    recent = [_hold_item(h) for h in all_holds if h.status != HoldStatus.pending][:5]

    return SimInboxResponse(
        pharmacy_id=pharm.id,
        pharmacy_name=pharm.name,
        pending_holds=pending,
        recent_holds=recent,
        pending_pings=[
            DashboardPingItem(
                id=p.id,
                medicine_ids=p.medicine_ids,
                medicine_names=[med_names.get(mid, f"#{mid}") for mid in p.medicine_ids],
                status=p.status,
                created_at=p.created_at,
            )
            for p in pending_pings
        ],
    )


@router.post("/holds/{hold_id}/respond", response_model=HoldOut)
@limiter.limit("60/minute")
def sim_respond_hold(
    request: Request,
    hold_id: int,
    payload: HoldRespondRequest,
    db: Session = Depends(get_db),
) -> HoldOut:
    del request
    return respond_to_hold(db, hold_id, decision=payload.decision)


@router.post("/pings/{ping_id}/answer", response_model=PingStatusItem)
@limiter.limit("60/minute")
def sim_answer_ping(
    request: Request,
    ping_id: int,
    payload: PingAnswerRequest,
    db: Session = Depends(get_db),
) -> PingStatusItem:
    del request
    return answer_ping(db, ping_id, payload.items)
