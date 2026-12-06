from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from schemas.search import PharmacyDetailOut, SearchRequest, SearchResponse
from services.search_service import get_pharmacy_detail, search_pharmacies

router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
@limiter.limit("60/minute")
def search_endpoint(
    request: Request,
    payload: SearchRequest,
    db: Session = Depends(get_db),
) -> SearchResponse:
    del request
    return search_pharmacies(db, payload)


@router.get("/pharmacies/{pharmacy_id}", response_model=PharmacyDetailOut)
@limiter.limit("60/minute")
def pharmacy_detail_endpoint(
    request: Request,
    pharmacy_id: int,
    medicine_ids: list[int] | None = Query(default=None),
    db: Session = Depends(get_db),
) -> PharmacyDetailOut:
    del request
    detail = get_pharmacy_detail(db, pharmacy_id, medicine_ids=medicine_ids)
    if detail is None:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    return detail
