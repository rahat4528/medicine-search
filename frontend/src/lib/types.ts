export interface Medicine {
  id: number;
  brand_name: string;
  generic_name: string;
  strength: string;
  dosage_form: string;
  company: string;
  rx_required: boolean;
}

export type ConfidenceStatusCode = "likely_in_stock" | "unconfirmed" | "likely_out" | "no_data";

export interface AlternativeStock {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  strength: string;
  dosage_form: string;
  company: string;
  rx_required: boolean;
  status_code: ConfidenceStatusCode;
  label: string;
  score: number | null;
  last_confirmed_at: string | null;
  freshness_label: string;
  sources: string[];
  disclaimer: string;
}

export interface MedicineStockStatus {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  strength: string;
  dosage_form: string;
  rx_required: boolean;
  status_code: ConfidenceStatusCode;
  label: string;
  score: number | null;
  last_confirmed_at: string | null;
  freshness_label: string;
  sources: string[];
  is_stale: boolean;
  covered_by_alternative: boolean;
  alternatives: AlternativeStock[];
}

export interface PharmacySearchResult {
  pharmacy_id: number;
  name: string;
  address: string;
  phone: string;
  lat: number;
  lng: number;
  distance_m: number;
  is_24h: boolean;
  is_verified: boolean;
  is_reliable: boolean;
  open_now: boolean;
  today_hours: string;
  coverage_count: number;
  direct_coverage_count: number;
  total_requested: number;
  covers_all: boolean;
  avg_confidence: number;
  has_stale_items: boolean;
  medicines: MedicineStockStatus[];
}

export interface SplitPharmacyStop {
  pharmacy_id: number;
  name: string;
  address: string;
  distance_m: number;
  open_now: boolean;
  covered_medicine_ids: number[];
  covered_medicine_names: string[];
}

export interface BestSplit {
  stops: SplitPharmacyStop[];
  total_covered: number;
  total_requested: number;
  explanation: string;
}

export interface SearchResponse {
  center: { lat: number; lng: number };
  radius_m: number;
  distance_backend: string;
  total_results: number;
  page: number;
  page_size: number;
  notice: string;
  emergency_notice: string;
  best_split: BestSplit | null;
  results: PharmacySearchResult[];
}

export interface PharmacyDetail {
  pharmacy_id: number;
  name: string;
  address: string;
  phone: string;
  lat: number;
  lng: number;
  is_24h: boolean;
  is_verified: boolean;
  is_reliable: boolean;
  open_now: boolean;
  today_hours: string;
  opening_hours: Record<string, string>;
  notice: string;
  emergency_notice: string;
  medicines: MedicineStockStatus[];
}

export interface SearchFilters {
  lat: number;
  lng: number;
  radius_m: number;
  include_alternatives: boolean;
  open_now_only: boolean;
  only_24h: boolean;
  usingGps: boolean;
}

export type StockStatus = "in_stock" | "low" | "out_of_stock";

export interface DashboardMedicineRow {
  medicine_id: number;
  brand_name: string;
  generic_name: string;
  strength: string;
  dosage_form: string;
  rx_required: boolean;
  latest_status: StockStatus | null;
  last_confirmed_at: string | null;
  freshness_label: string;
}

export interface DashboardHoldItem {
  id: number;
  medicine_ids: number[];
  medicine_names: string[];
  patient_first_name: string;
  patient_phone: string | null;
  status: string;
  created_at: string;
  expires_at: string;
}

export interface DashboardPingItem {
  id: number;
  medicine_ids: number[];
  medicine_names: string[];
  status: string;
  created_at: string;
}

export interface PharmacyDashboard {
  pharmacy_id: number;
  name: string;
  address: string;
  phone: string;
  is_24h: boolean;
  is_verified: boolean;
  opening_hours: Record<string, string>;
  medicines: DashboardMedicineRow[];
  pending_holds: DashboardHoldItem[];
  pending_pings: DashboardPingItem[];
}

export interface BulkCsvResponse {
  total_rows: number;
  applied: boolean;
  applied_count: number;
  matched: Array<{
    row_number: number;
    raw_medicine: string;
    raw_strength: string;
    parsed_status: StockStatus;
    medicine_id: number;
    matched_brand: string;
    matched_generic: string;
    matched_strength: string;
  }>;
  unmatched: Array<{
    row_number: number;
    raw_medicine: string;
    raw_strength: string;
    raw_status: string;
    reason: string;
  }>;
}

export type HoldStatus = "pending" | "accepted" | "declined" | "expired" | "cancelled";

export interface HoldResponse {
  id: number;
  pharmacy_id: number;
  pharmacy_name: string;
  pharmacy_phone: string;
  pharmacy_address: string;
  pharmacy_lat: number;
  pharmacy_lng: number;
  medicine_ids: number[];
  medicines: Array<{
    id: number;
    brand_name: string;
    strength: string;
    dosage_form: string;
  }>;
  patient_first_name: string;
  has_phone: boolean;
  status: HoldStatus;
  notice: string;
  created_at: string;
  expires_at: string;
  responded_at: string | null;
}

export interface SimPharmacySummary {
  id: number;
  name: string;
  address: string;
  is_24h: boolean;
  pending_holds_count: number;
  pending_pings_count: number;
}

export interface SimInbox {
  pharmacy_id: number;
  pharmacy_name: string;
  pending_holds: DashboardHoldItem[];
  recent_holds: DashboardHoldItem[];
  pending_pings: DashboardPingItem[];
}

export interface VerifyNowResponse {
  ping_ids: number[];
  pinged_pharmacy_ids: number[];
  skipped_cooldown_ids: number[];
}

export interface PingStatusBatchResponse {
  pings: Array<{
    id: number;
    pharmacy_id: number;
    status: "pending" | "answered" | "expired";
    created_at: string;
    answered_at: string | null;
  }>;
  all_answered: boolean;
}

export interface ScanCandidate {
  raw_text: string;
  matched_medicine: Medicine | null;
  match_score: number;
}

export interface PrescriptionScanResponse {
  candidates: ScanCandidate[];
  honesty_notice: string;
  llm_cleanup_used: boolean;
  message: string | null;
}

export interface AdminPharmacy {
  id: number;
  name: string;
  address: string;
  phone: string;
  lat: number;
  lng: number;
  license_number: string | null;
  is_24h: boolean;
  is_verified: boolean;
  status: "pending" | "approved" | "rejected";
  created_at: string;
}

export interface AdminApproveResponse {
  pharmacy_id: number;
  status: string;
  is_verified: boolean;
  dashboard_token: string;
  dashboard_url: string;
}

export interface DemandInsightsResponse {
  days: number;
  total_events: number;
  items: Array<{
    medicine_id: number;
    brand_name: string;
    generic_name: string;
    strength: string;
    area_cell: string;
    unavailable_count: number;
    total_searches: number;
  }>;
}

