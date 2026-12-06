from pydantic import BaseModel

from schemas.medicine import MedicineOut


class ScanCandidateOut(BaseModel):
    raw_text: str
    matched_medicine: MedicineOut | None = None
    match_score: float = 0.0


class PrescriptionScanResponse(BaseModel):
    candidates: list[ScanCandidateOut]
    honesty_notice: str
    llm_cleanup_used: bool
    message: str | None = None
