from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from bot.telegram_bot import send_ping_to_telegram
from models import (
    Medicine,
    Pharmacy,
    PharmacyStatus,
    PingRequest,
    PingStatus,
    StockReport,
    StockSource,
    StockStatus,
)
from schemas.pharmacy import PingAnswerItem


class VerifyNowRequest(BaseModel):
    pharmacy_ids: list[int] = Field(..., min_length=1, max_length=10)
    medicine_ids: list[int] = Field(..., min_length=1, max_length=25)


class VerifyNowResponse(BaseModel):
    ping_ids: list[int]
    pinged_pharmacy_ids: list[int]
    skipped_cooldown_ids: list[int]


class PingStatusItem(BaseModel):
    id: int
    pharmacy_id: int
    status: PingStatus
    created_at: datetime
    answered_at: datetime | None = None


class PingStatusBatchResponse(BaseModel):
    pings: list[PingStatusItem]
    all_answered: bool


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def create_verify_pings(
    db: Session,
    payload: VerifyNowRequest,
    *,
    now: datetime | None = None,
) -> VerifyNowResponse:
    settings = get_settings()
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    cooldown_cutoff = ref_now - timedelta(minutes=settings.ping_cooldown_minutes)

    unique_med_ids = list(dict.fromkeys(payload.medicine_ids))
    meds = list(
        db.execute(select(Medicine).where(Medicine.id.in_(unique_med_ids))).scalars().all()
    )
    if len(meds) != len(unique_med_ids):
        raise HTTPException(status_code=400, detail="One or more medicines were not found")

    # Max 3 pharmacies per Verify Now action
    candidate_ids = list(dict.fromkeys(payload.pharmacy_ids))[:3]
    pharmacies = {
        p.id: p
        for p in db.execute(
            select(Pharmacy).where(
                Pharmacy.id.in_(candidate_ids),
                Pharmacy.status == PharmacyStatus.approved,
            )
        )
        .scalars()
        .all()
    }

    ping_ids: list[int] = []
    pinged_pharmacy_ids: list[int] = []
    skipped_cooldown_ids: list[int] = []

    for pid in candidate_ids:
        pharm = pharmacies.get(pid)
        if pharm is None:
            continue

        recent_ping = db.execute(
            select(PingRequest.id)
            .where(
                PingRequest.pharmacy_id == pid,
                PingRequest.created_at >= cooldown_cutoff,
            )
            .limit(1)
        ).first()
        if recent_ping is not None:
            skipped_cooldown_ids.append(pid)
            continue

        ping = PingRequest(
            pharmacy_id=pid,
            medicine_ids=unique_med_ids,
            status=PingStatus.pending,
            created_at=ref_now,
        )
        db.add(ping)
        db.flush()
        ping_ids.append(ping.id)
        pinged_pharmacy_ids.append(pid)
        send_ping_to_telegram(pharm, ping.id, meds)

    db.commit()
    return VerifyNowResponse(
        ping_ids=ping_ids,
        pinged_pharmacy_ids=pinged_pharmacy_ids,
        skipped_cooldown_ids=skipped_cooldown_ids,
    )


def get_ping_statuses(db: Session, ping_ids: list[int]) -> PingStatusBatchResponse:
    if not ping_ids:
        return PingStatusBatchResponse(pings=[], all_answered=True)

    pings = list(
        db.execute(select(PingRequest).where(PingRequest.id.in_(ping_ids))).scalars().all()
    )
    items = [
        PingStatusItem(
            id=p.id,
            pharmacy_id=p.pharmacy_id,
            status=p.status,
            created_at=_ensure_utc(p.created_at),
            answered_at=_ensure_utc(p.answered_at) if p.answered_at else None,
        )
        for p in pings
    ]
    all_answered = bool(items) and all(p.status == PingStatus.answered for p in items)
    return PingStatusBatchResponse(pings=items, all_answered=all_answered)


def answer_ping(
    db: Session,
    ping_id: int,
    items: list[PingAnswerItem],
    *,
    pharmacy_id: int | None = None,
    now: datetime | None = None,
) -> PingStatusItem:
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    ping = db.get(PingRequest, ping_id)
    if ping is None:
        raise HTTPException(status_code=404, detail="Ping request not found")
    if pharmacy_id is not None and ping.pharmacy_id != pharmacy_id:
        raise HTTPException(status_code=403, detail="Ping does not belong to this pharmacy")

    allowed_meds = set(ping.medicine_ids)
    for item in items:
        if item.medicine_id not in allowed_meds:
            continue
        db.add(
            StockReport(
                pharmacy_id=ping.pharmacy_id,
                medicine_id=item.medicine_id,
                status=StockStatus.in_stock if item.available else StockStatus.out_of_stock,
                source=StockSource.ping_reply,
                reported_at=ref_now,
            )
        )

    ping.status = PingStatus.answered
    ping.answered_at = ref_now
    db.commit()
    db.refresh(ping)

    return PingStatusItem(
        id=ping.id,
        pharmacy_id=ping.pharmacy_id,
        status=ping.status,
        created_at=_ensure_utc(ping.created_at),
        answered_at=_ensure_utc(ping.answered_at) if ping.answered_at else None,
    )
