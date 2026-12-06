from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from services.ping_service import (
    PingStatusBatchResponse,
    VerifyNowRequest,
    VerifyNowResponse,
    create_verify_pings,
    get_ping_statuses,
)

router = APIRouter(prefix="/api/pings", tags=["pings"])


@router.post("/verify", response_model=VerifyNowResponse)
@limiter.limit("12/minute")
def verify_now_endpoint(
    request: Request,
    payload: VerifyNowRequest,
    db: Session = Depends(get_db),
) -> VerifyNowResponse:
    del request
    return create_verify_pings(db, payload)


@router.get("/status", response_model=PingStatusBatchResponse)
@limiter.limit("90/minute")
def ping_status_endpoint(
    request: Request,
    ping_ids: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
) -> PingStatusBatchResponse:
    del request
    try:
        ids = [int(x.strip()) for x in ping_ids.split(",") if x.strip()]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid ping_ids parameter") from exc
    return get_ping_statuses(db, ids[:10])
