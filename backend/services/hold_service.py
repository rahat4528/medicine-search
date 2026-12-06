from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from bot.telegram_bot import send_hold_to_telegram
from models import HoldRequest, HoldStatus, Medicine, Pharmacy, PharmacyStatus
from schemas.hold import HoldCreateRequest, HoldMedicineSummary, HoldOut

HOLD_NOTICE = "Request to hold. The pharmacy will confirm."


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_hold_out(db: Session, hold: HoldRequest) -> HoldOut:
    pharm = db.get(Pharmacy, hold.pharmacy_id)
    meds = db.execute(select(Medicine).where(Medicine.id.in_(hold.medicine_ids))).scalars().all()
    med_by_id = {m.id: m for m in meds}
    med_summaries = [
        HoldMedicineSummary(
            id=mid,
            brand_name=med_by_id[mid].brand_name,
            strength=med_by_id[mid].strength,
            dosage_form=med_by_id[mid].dosage_form,
        )
        for mid in hold.medicine_ids
        if mid in med_by_id
    ]
    return HoldOut(
        id=hold.id,
        pharmacy_id=hold.pharmacy_id,
        pharmacy_name=pharm.name if pharm else "Pharmacy",
        pharmacy_phone=pharm.phone if pharm else "",
        pharmacy_address=pharm.address if pharm else "",
        pharmacy_lat=pharm.lat if pharm else 0.0,
        pharmacy_lng=pharm.lng if pharm else 0.0,
        medicine_ids=hold.medicine_ids,
        medicines=med_summaries,
        patient_first_name=hold.patient_first_name,
        has_phone=bool(hold.patient_phone),
        status=hold.status,
        notice=HOLD_NOTICE,
        created_at=_ensure_utc(hold.created_at),
        expires_at=_ensure_utc(hold.expires_at),
        responded_at=_ensure_utc(hold.responded_at) if hold.responded_at else None,
    )


def create_hold(
    db: Session,
    payload: HoldCreateRequest,
    *,
    now: datetime | None = None,
) -> HoldOut:
    settings = get_settings()
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))

    pharm = db.get(Pharmacy, payload.pharmacy_id)
    if pharm is None or pharm.status != PharmacyStatus.approved:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    unique_med_ids = list(dict.fromkeys(payload.medicine_ids))
    meds = db.execute(select(Medicine).where(Medicine.id.in_(unique_med_ids))).scalars().all()
    if len(meds) != len(unique_med_ids):
        raise HTTPException(status_code=400, detail="One or more medicines were not found")

    phone = payload.patient_phone.strip() if payload.patient_phone else None
    if phone == "":
        phone = None

    hold = HoldRequest(
        pharmacy_id=pharm.id,
        medicine_ids=unique_med_ids,
        patient_first_name=payload.patient_first_name.strip(),
        patient_phone=phone,
        session_id=payload.session_id.strip(),
        status=HoldStatus.pending,
        created_at=ref_now,
        expires_at=ref_now + timedelta(minutes=settings.hold_expiry_minutes),
    )
    db.add(hold)
    db.commit()
    db.refresh(hold)
    send_hold_to_telegram(pharm, hold.id, hold.patient_first_name, meds)
    return _to_hold_out(db, hold)


def get_hold(
    db: Session,
    hold_id: int,
    *,
    now: datetime | None = None,
) -> HoldOut:
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    hold = db.get(HoldRequest, hold_id)
    if hold is None:
        raise HTTPException(status_code=404, detail="Hold request not found")

    if hold.status == HoldStatus.pending and ref_now >= _ensure_utc(hold.expires_at):
        hold.status = HoldStatus.expired
        hold.responded_at = ref_now
        db.commit()
        db.refresh(hold)

    return _to_hold_out(db, hold)


def cancel_hold(
    db: Session,
    hold_id: int,
    *,
    session_id: str,
    now: datetime | None = None,
) -> HoldOut:
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    hold = db.get(HoldRequest, hold_id)
    if hold is None:
        raise HTTPException(status_code=404, detail="Hold request not found")
    if hold.session_id != session_id.strip():
        raise HTTPException(status_code=403, detail="Session does not own this hold request")

    if hold.status == HoldStatus.pending and ref_now >= _ensure_utc(hold.expires_at):
        hold.status = HoldStatus.expired
        hold.responded_at = ref_now
        db.commit()
        raise HTTPException(status_code=409, detail="Hold request has already expired")

    if hold.status != HoldStatus.pending:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot cancel hold request in status '{hold.status.value}'",
        )

    hold.status = HoldStatus.cancelled
    hold.responded_at = ref_now
    db.commit()
    db.refresh(hold)
    return _to_hold_out(db, hold)


def respond_to_hold(
    db: Session,
    hold_id: int,
    *,
    decision: str,
    pharmacy_id: int | None = None,
    now: datetime | None = None,
) -> HoldOut:
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    hold = db.get(HoldRequest, hold_id)
    if hold is None:
        raise HTTPException(status_code=404, detail="Hold request not found")
    if pharmacy_id is not None and hold.pharmacy_id != pharmacy_id:
        raise HTTPException(status_code=403, detail="Hold does not belong to this pharmacy")

    if hold.status == HoldStatus.pending and ref_now >= _ensure_utc(hold.expires_at):
        hold.status = HoldStatus.expired
        hold.responded_at = ref_now
        db.commit()
        raise HTTPException(status_code=409, detail="Hold request has expired")

    if hold.status != HoldStatus.pending:
        raise HTTPException(
            status_code=409,
            detail=f"Hold request already closed with status '{hold.status.value}'",
        )

    hold.status = HoldStatus.accepted if decision == "accept" else HoldStatus.declined
    hold.responded_at = ref_now
    db.commit()
    db.refresh(hold)
    return _to_hold_out(db, hold)


def run_hold_maintenance(db: Session, *, now: datetime | None = None) -> dict[str, int]:
    """Expire overdue pending holds and purge patient_phone 24h after close."""
    settings = get_settings()
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))
    phone_cutoff = ref_now - timedelta(hours=settings.phone_retention_hours)

    expired_count = 0
    pending_overdue = db.execute(
        select(HoldRequest).where(
            HoldRequest.status == HoldStatus.pending,
            HoldRequest.expires_at <= ref_now,
        )
    ).scalars().all()
    for h in pending_overdue:
        h.status = HoldStatus.expired
        h.responded_at = h.responded_at or ref_now
        expired_count += 1

    purged_phones = 0
    closed_with_phone = db.execute(
        select(HoldRequest).where(
            HoldRequest.status != HoldStatus.pending,
            HoldRequest.patient_phone.is_not(None),
        )
    ).scalars().all()
    for h in closed_with_phone:
        closed_at = _ensure_utc(h.responded_at or h.expires_at)
        if closed_at <= phone_cutoff:
            h.patient_phone = None
            purged_phones += 1

    if expired_count or purged_phones:
        db.commit()

    return {"expired_holds": expired_count, "purged_phones": purged_phones}
