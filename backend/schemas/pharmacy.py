from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from models.enums import HoldStatus, PingStatus, StockStatus


class DashboardMedicineRow(BaseModel):
    medicine_id: int
    brand_name: str
    generic_name: str
    strength: str
    dosage_form: str
    rx_required: bool
    latest_status: StockStatus | None = None
    last_confirmed_at: datetime | None = None
    freshness_label: str


class DashboardHoldItem(BaseModel):
    id: int
    medicine_ids: list[int]
    medicine_names: list[str]
    patient_first_name: str
    patient_phone: str | None = None
    status: HoldStatus
    created_at: datetime
    expires_at: datetime


class DashboardPingItem(BaseModel):
    id: int
    medicine_ids: list[int]
    medicine_names: list[str]
    status: PingStatus
    created_at: datetime


class PharmacyDashboardOut(BaseModel):
    pharmacy_id: int
    name: str
    address: str
    phone: str
    is_24h: bool
    is_verified: bool
    opening_hours: dict[str, str]
    medicines: list[DashboardMedicineRow]
    pending_holds: list[DashboardHoldItem]
    pending_pings: list[DashboardPingItem]


class UpdateStockRequest(BaseModel):
    medicine_id: int
    status: StockStatus


class UpdateStockResponse(BaseModel):
    pharmacy_id: int
    medicine_id: int
    status: StockStatus
    reported_at: datetime


class UpdateHoursRequest(BaseModel):
    is_24h: bool
    opening_hours: dict[str, str] = Field(default_factory=dict)


class CsvMatchedRow(BaseModel):
    row_number: int
    raw_medicine: str
    raw_strength: str
    parsed_status: StockStatus
    medicine_id: int
    matched_brand: str
    matched_generic: str
    matched_strength: str


class CsvUnmatchedRow(BaseModel):
    row_number: int
    raw_medicine: str
    raw_strength: str
    raw_status: str
    reason: str


class BulkCsvResponse(BaseModel):
    total_rows: int
    applied: bool
    applied_count: int
    matched: list[CsvMatchedRow]
    unmatched: list[CsvUnmatchedRow]


class HoldDecisionRequest(BaseModel):
    decision: Literal["accept", "decline"]


class PingAnswerItem(BaseModel):
    medicine_id: int
    available: bool


class PingAnswerRequest(BaseModel):
    items: list[PingAnswerItem] = Field(..., min_length=1)
