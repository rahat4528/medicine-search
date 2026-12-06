from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from schemas.medicine import (
    AlternativesResponse,
    MedicineOut,
    MedicineSuggestResponse,
    NormalizeCandidate,
    NormalizeResponse,
)
from services.medicine_service import alternatives, normalize, suggest_medicines

router = APIRouter(prefix="/api/medicines", tags=["medicines"])


class NormalizeRequest(BaseModel):
    raw_text: str = Field(..., min_length=1, max_length=200)
    limit: int = Field(default=5, ge=1, le=10)


@router.get("/suggest", response_model=MedicineSuggestResponse)
@limiter.limit("60/minute")
def suggest(
    request: Request,
    q: str = Query(default="", max_length=120),
    db: Session = Depends(get_db),
) -> MedicineSuggestResponse:
    del request
    items = suggest_medicines(q, db, limit=10)
    return MedicineSuggestResponse(
        query=q,
        items=[MedicineOut.model_validate(m) for m in items],
    )


@router.post("/normalize", response_model=NormalizeResponse)
@limiter.limit("60/minute")
def normalize_endpoint(
    request: Request,
    payload: NormalizeRequest,
    db: Session = Depends(get_db),
) -> NormalizeResponse:
    del request
    matches = normalize(payload.raw_text, db, limit=payload.limit)
    return NormalizeResponse(
        raw_text=payload.raw_text,
        candidates=[
            NormalizeCandidate(medicine=MedicineOut.model_validate(m), score=score)
            for m, score in matches
        ],
    )


@router.get("/{medicine_id}/alternatives", response_model=AlternativesResponse)
@limiter.limit("60/minute")
def get_alternatives(
    request: Request,
    medicine_id: int,
    db: Session = Depends(get_db),
) -> AlternativesResponse:
    del request
    target, alts = alternatives(medicine_id, db)
    if target is None:
        raise HTTPException(status_code=404, detail="Medicine not found")
    return AlternativesResponse(
        medicine=MedicineOut.model_validate(target),
        disclaimer="Alternative: same generic. Ask the pharmacist to confirm.",
        alternatives=[MedicineOut.model_validate(a) for a in alts],
    )
