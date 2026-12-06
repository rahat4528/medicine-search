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
