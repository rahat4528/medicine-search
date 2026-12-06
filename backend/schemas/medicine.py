from pydantic import BaseModel, Field


class MedicineOut(BaseModel):
    id: int
    brand_name: str
    generic_name: str
    strength: str
    dosage_form: str
    company: str
    rx_required: bool

    model_config = {"from_attributes": True}


class MedicineSuggestResponse(BaseModel):
    query: str
    items: list[MedicineOut]


class NormalizeCandidate(BaseModel):
    medicine: MedicineOut
    score: float = Field(..., ge=0.0, le=100.0)


class NormalizeResponse(BaseModel):
    raw_text: str
    candidates: list[NormalizeCandidate]


class AlternativesResponse(BaseModel):
    medicine: MedicineOut
    disclaimer: str
    alternatives: list[MedicineOut]
