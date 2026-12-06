from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.limiter import limiter
from schemas.ocr import PrescriptionScanResponse
from services.ocr_service import MAX_UPLOAD_BYTES, scan_prescription_bytes

router = APIRouter(prefix="/api/prescription", tags=["prescription"])


@router.post("/scan", response_model=PrescriptionScanResponse)
@limiter.limit("10/minute")
async def scan_prescription_endpoint(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> PrescriptionScanResponse:
    del request
    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds 8 MB limit")
    return scan_prescription_bytes(db, raw_bytes)
