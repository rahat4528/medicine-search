from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from models.enums import HoldStatus


class HoldCreateRequest(BaseModel):
    pharmacy_id: int
    medicine_ids: list[int] = Field(..., min_length=1, max_length=25)
    patient_first_name: str = Field(..., min_length=1, max_length=60)
    patient_phone: str | None = Field(default=None, max_length=24)
    session_id: str = Field(..., min_length=3, max_length=120)


class HoldCancelRequest(BaseModel):
    session_id: str = Field(..., min_length=3, max_length=120)


class HoldRespondRequest(BaseModel):
    decision: Literal["accept", "decline"]


class HoldMedicineSummary(BaseModel):
    id: int
    brand_name: str
    strength: str
    dosage_form: str


class HoldOut(BaseModel):
    id: int
    pharmacy_id: int
    pharmacy_name: str
    pharmacy_phone: str
    pharmacy_address: str
    pharmacy_lat: float
    pharmacy_lng: float
    medicine_ids: list[int]
    medicines: list[HoldMedicineSummary]
    patient_first_name: str
    has_phone: bool
    status: HoldStatus
    notice: str
    created_at: datetime
    expires_at: datetime
    responded_at: datetime | None = None
