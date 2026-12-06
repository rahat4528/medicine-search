from datetime import datetime

from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)
    radius_m: int | None = Field(default=None, ge=200, le=15000)
    medicine_ids: list[int] = Field(..., min_length=1, max_length=25)
    include_alternatives: bool = True
    open_now_only: bool = False
    only_24h: bool = False
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=15, ge=1, le=30)


class AlternativeStockOut(BaseModel):
    medicine_id: int
    brand_name: str
    generic_name: str
    strength: str
    dosage_form: str
    company: str
    rx_required: bool
    status_code: str
    label: str
    score: float | None
    last_confirmed_at: datetime | None
    freshness_label: str
    sources: list[str]
    disclaimer: str


class MedicineStockStatusOut(BaseModel):
    medicine_id: int
    brand_name: str
    generic_name: str
    strength: str
    dosage_form: str
    rx_required: bool
    status_code: str
    label: str
    score: float | None
    last_confirmed_at: datetime | None
    freshness_label: str
    sources: list[str]
    is_stale: bool
    covered_by_alternative: bool = False
    alternatives: list[AlternativeStockOut] = []


class PharmacySearchResultOut(BaseModel):
    pharmacy_id: int
    name: str
    address: str
    phone: str
    lat: float
    lng: float
    distance_m: float
    is_24h: bool
    is_verified: bool
    is_reliable: bool = False
    open_now: bool
    today_hours: str
    coverage_count: int
    direct_coverage_count: int
    total_requested: int
    covers_all: bool
    avg_confidence: float
    has_stale_items: bool
    medicines: list[MedicineStockStatusOut]


class SplitPharmacyStopOut(BaseModel):
    pharmacy_id: int
    name: str
    address: str
    distance_m: float
    open_now: bool
    covered_medicine_ids: list[int]
    covered_medicine_names: list[str]


class BestSplitOut(BaseModel):
    stops: list[SplitPharmacyStopOut]
    total_covered: int
    total_requested: int
    explanation: str


class SearchResponse(BaseModel):
    center: dict[str, float]
    radius_m: int
    distance_backend: str
    total_results: int
    page: int
    page_size: int
    notice: str
    emergency_notice: str
    best_split: BestSplitOut | None
    results: list[PharmacySearchResultOut]


class PharmacyDetailOut(BaseModel):
    pharmacy_id: int
    name: str
    address: str
    phone: str
    lat: float
    lng: float
    is_24h: bool
    is_verified: bool
    is_reliable: bool = False
    open_now: bool
    today_hours: str
    opening_hours: dict[str, str]
    notice: str
    emergency_notice: str
    medicines: list[MedicineStockStatusOut]
