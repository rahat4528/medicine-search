from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from models import Medicine, Pharmacy, PharmacyStatus, StockReport, StockSource, StockStatus
from services.confidence_service import check_crowd_rate_limit, compute_confidence

router = APIRouter(prefix="/api/reports", tags=["reports"])


class CrowdReportRequest(BaseModel):
    pharmacy_id: int
    medicine_id: int
    found: bool
    session_id: str = Field(..., min_length=3, max_length=120)


class CrowdReportResponse(BaseModel):
    pharmacy_id: int
    medicine_id: int
    status_code: str
    label: str
    score: float | None
    freshness_label: str
    sources: list[str]


@router.post("/crowd", response_model=CrowdReportResponse)
@limiter.limit("12/minute")
def submit_crowd_report(
    request: Request,
    payload: CrowdReportRequest,
    db: Session = Depends(get_db),
) -> CrowdReportResponse:
    del request
    pharm = db.get(Pharmacy, payload.pharmacy_id)
    if pharm is None or pharm.status != PharmacyStatus.approved:
        raise HTTPException(status_code=404, detail="Pharmacy not found")

    med = db.get(Medicine, payload.medicine_id)
    if med is None:
        raise HTTPException(status_code=404, detail="Medicine not found")

    now = datetime.now(timezone.utc)
    if not check_crowd_rate_limit(
        db,
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        reporter_session=payload.session_id.strip(),
        now=now,
    ):
        raise HTTPException(
            status_code=429,
            detail="You already submitted a report for this medicine here in the last 10 minutes.",
        )

    db.add(
        StockReport(
            pharmacy_id=pharm.id,
            medicine_id=med.id,
            status=StockStatus.in_stock if payload.found else StockStatus.out_of_stock,
            source=StockSource.crowd,
            reporter_session=payload.session_id.strip(),
            reported_at=now,
        )
    )
    db.commit()

    reports = db.execute(
        select(StockReport).where(
            StockReport.pharmacy_id == pharm.id,
            StockReport.medicine_id == med.id,
        )
    ).scalars().all()
    conf = compute_confidence(list(reports), now=now)

    return CrowdReportResponse(
        pharmacy_id=pharm.id,
        medicine_id=med.id,
        status_code=conf.status_code,
        label=conf.label,
        score=conf.score,
        freshness_label=conf.freshness_label,
        sources=conf.sources,
    )
