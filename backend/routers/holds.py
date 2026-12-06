from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from schemas.hold import HoldCancelRequest, HoldCreateRequest, HoldOut
from services.hold_service import cancel_hold, create_hold, get_hold

router = APIRouter(prefix="/api/holds", tags=["holds"])


@router.post("", response_model=HoldOut)
@limiter.limit("15/minute")
def create_hold_endpoint(
    request: Request,
    payload: HoldCreateRequest,
    db: Session = Depends(get_db),
) -> HoldOut:
    del request
    return create_hold(db, payload)


@router.get("/{hold_id}", response_model=HoldOut)
@limiter.limit("90/minute")
def get_hold_endpoint(
    request: Request,
    hold_id: int,
    db: Session = Depends(get_db),
) -> HoldOut:
    del request
    return get_hold(db, hold_id)


@router.post("/{hold_id}/cancel", response_model=HoldOut)
@limiter.limit("30/minute")
def cancel_hold_endpoint(
    request: Request,
    hold_id: int,
    payload: HoldCancelRequest,
    db: Session = Depends(get_db),
) -> HoldOut:
    del request
    return cancel_hold(db, hold_id, session_id=payload.session_id)
