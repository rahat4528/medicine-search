from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from models import Pharmacy
from schemas.hold import HoldOut, HoldRespondRequest
from schemas.pharmacy import (
    BulkCsvResponse,
    PharmacyDashboardOut,
    PingAnswerRequest,
    UpdateHoursRequest,
    UpdateStockRequest,
    UpdateStockResponse,
)
from services.hold_service import respond_to_hold
from services.pharmacy_service import (
    authenticate_pharmacy_token,
    get_pharmacy_dashboard,
    process_bulk_csv,
    update_pharmacy_hours,
    update_pharmacy_stock,
)
from services.ping_service import PingStatusItem, answer_ping

router = APIRouter(prefix="/api/pharmacy", tags=["pharmacy-dashboard"])

MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB


def require_pharmacy(
    x_pharmacy_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> Pharmacy:
    return authenticate_pharmacy_token(db, x_pharmacy_token or token)


@router.get("/me", response_model=PharmacyDashboardOut)
@limiter.limit("60/minute")
def pharmacy_me(
    request: Request,
    q: str = Query(default="", max_length=100),
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> PharmacyDashboardOut:
    del request
    return get_pharmacy_dashboard(db, pharmacy, query=q)


@router.post("/stock", response_model=UpdateStockResponse)
@limiter.limit("90/minute")
def set_stock(
    request: Request,
    payload: UpdateStockRequest,
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> UpdateStockResponse:
    del request
    rep = update_pharmacy_stock(
        db,
        pharmacy,
        medicine_id=payload.medicine_id,
        status=payload.status,
    )
    return UpdateStockResponse(
        pharmacy_id=rep.pharmacy_id,
        medicine_id=rep.medicine_id,
        status=rep.status,
        reported_at=rep.reported_at,
    )


@router.put("/hours", response_model=PharmacyDashboardOut)
@limiter.limit("30/minute")
def update_hours(
    request: Request,
    payload: UpdateHoursRequest,
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> PharmacyDashboardOut:
    del request
    updated = update_pharmacy_hours(
        db,
        pharmacy,
        is_24h=payload.is_24h,
        opening_hours=payload.opening_hours,
    )
    return get_pharmacy_dashboard(db, updated)


@router.post("/stock/bulk-csv", response_model=BulkCsvResponse)
@limiter.limit("20/minute")
async def bulk_csv(
    request: Request,
    file: UploadFile = File(...),
    apply: bool = Form(default=False),
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> BulkCsvResponse:
    del request
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV file exceeds 2 MB limit")
    return process_bulk_csv(db, pharmacy, csv_bytes=raw, apply=apply)


@router.post("/holds/{hold_id}/respond", response_model=HoldOut)
@limiter.limit("60/minute")
def pharmacy_respond_hold(
    request: Request,
    hold_id: int,
    payload: HoldRespondRequest,
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> HoldOut:
    del request
    return respond_to_hold(db, hold_id, decision=payload.decision, pharmacy_id=pharmacy.id)


@router.post("/pings/{ping_id}/answer", response_model=PingStatusItem)
@limiter.limit("60/minute")
def pharmacy_answer_ping(
    request: Request,
    ping_id: int,
    payload: PingAnswerRequest,
    pharmacy: Pharmacy = Depends(require_pharmacy),
    db: Session = Depends(get_db),
) -> PingStatusItem:
    del request
    return answer_ping(db, ping_id, payload.items, pharmacy_id=pharmacy.id)
