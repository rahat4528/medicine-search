import type {
  AdminApproveResponse,
  AdminPharmacy,
  BulkCsvResponse,
  DemandInsightsResponse,
  HoldResponse,
  Medicine,
  PharmacyDashboard,
  PharmacyDetail,
  PingStatusBatchResponse,
  PrescriptionScanResponse,
  SearchFilters,
  SearchResponse,
  SimInbox,
  SimPharmacySummary,
  StockStatus,
  VerifyNowResponse,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export const DEFAULT_CENTER = {
  lat: Number(import.meta.env.VITE_DEFAULT_CENTER_LAT ?? 23.7925),
  lng: Number(import.meta.env.VITE_DEFAULT_CENTER_LNG ?? 90.4143),
};

export const DEFAULT_RADIUS_M = Number(import.meta.env.VITE_DEFAULT_RADIUS_M ?? 3000);

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export async function suggestMedicines(query: string): Promise<Medicine[]> {
  const res = await requestJson<{ query: string; items: Medicine[] }>(
    `/api/medicines/suggest?q=${encodeURIComponent(query)}`
  );
  return res.items;
}

export async function searchPharmacies(
  medicineIds: number[],
  filters: SearchFilters
): Promise<SearchResponse> {
  return requestJson<SearchResponse>("/api/search", {
    method: "POST",
    body: JSON.stringify({
      lat: filters.lat,
      lng: filters.lng,
      radius_m: filters.radius_m,
      medicine_ids: medicineIds,
      include_alternatives: filters.include_alternatives,
      open_now_only: filters.open_now_only,
      only_24h: filters.only_24h,
      page: 1,
      page_size: 30,
    }),
  });
}

export async function getPharmacyDetail(
  pharmacyId: number,
  medicineIds?: number[]
): Promise<PharmacyDetail> {
  const qs =
    medicineIds && medicineIds.length > 0
      ? `?${medicineIds.map((id) => `medicine_ids=${id}`).join("&")}`
      : "";
  return requestJson<PharmacyDetail>(`/api/pharmacies/${pharmacyId}${qs}`);
}

export async function getPharmacyDashboard(
  token: string,
  q = ""
): Promise<PharmacyDashboard> {
  return requestJson<PharmacyDashboard>(
    `/api/pharmacy/me?q=${encodeURIComponent(q)}`,
    {
      headers: { "X-Pharmacy-Token": token },
    }
  );
}

export async function updatePharmacyStock(
  token: string,
  medicineId: number,
  status: StockStatus
): Promise<void> {
  await requestJson("/api/pharmacy/stock", {
    method: "POST",
    headers: { "X-Pharmacy-Token": token },
    body: JSON.stringify({ medicine_id: medicineId, status }),
  });
}

export async function updatePharmacyHours(
  token: string,
  is24h: boolean,
  openingHours: Record<string, string>
): Promise<PharmacyDashboard> {
  return requestJson<PharmacyDashboard>("/api/pharmacy/hours", {
    method: "PUT",
    headers: { "X-Pharmacy-Token": token },
    body: JSON.stringify({ is_24h: is24h, opening_hours: openingHours }),
  });
}

export async function uploadPharmacyBulkCsv(
  token: string,
  file: File,
  apply: boolean
): Promise<BulkCsvResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("apply", String(apply));
  const res = await fetch(`${API_BASE}/api/pharmacy/stock/bulk-csv`, {
    method: "POST",
    headers: { "X-Pharmacy-Token": token },
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(body?.detail ?? `HTTP ${res.status}`, res.status);
  }
  return (await res.json()) as BulkCsvResponse;
}

export async function createHoldRequest(payload: {
  pharmacy_id: number;
  medicine_ids: number[];
  patient_first_name: string;
  patient_phone?: string;
  session_id: string;
}): Promise<HoldResponse> {
  return requestJson<HoldResponse>("/api/holds", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getHoldRequest(holdId: number): Promise<HoldResponse> {
  return requestJson<HoldResponse>(`/api/holds/${holdId}`);
}

export async function cancelHoldRequest(holdId: number, sessionId: string): Promise<HoldResponse> {
  return requestJson<HoldResponse>(`/api/holds/${holdId}/cancel`, {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId }),
  });
}

export async function respondHoldFromDashboard(
  token: string,
  holdId: number,
  decision: "accept" | "decline"
): Promise<HoldResponse> {
  return requestJson<HoldResponse>(`/api/pharmacy/holds/${holdId}/respond`, {
    method: "POST",
    headers: { "X-Pharmacy-Token": token },
    body: JSON.stringify({ decision }),
  });
}

export async function listSimPharmacies(): Promise<SimPharmacySummary[]> {
  return requestJson<SimPharmacySummary[]>("/api/sim/pharmacies");
}

export async function getSimInbox(pharmacyId: number): Promise<SimInbox> {
  return requestJson<SimInbox>(`/api/sim/inbox?pharmacy_id=${pharmacyId}`);
}

export async function simRespondHold(
  holdId: number,
  decision: "accept" | "decline"
): Promise<HoldResponse> {
  return requestJson<HoldResponse>(`/api/sim/holds/${holdId}/respond`, {
    method: "POST",
    body: JSON.stringify({ decision }),
  });
}

export async function verifyNowPings(
  pharmacyIds: number[],
  medicineIds: number[]
): Promise<VerifyNowResponse> {
  return requestJson<VerifyNowResponse>("/api/pings/verify", {
    method: "POST",
    body: JSON.stringify({ pharmacy_ids: pharmacyIds, medicine_ids: medicineIds }),
  });
}

export async function getPingStatuses(pingIds: number[]): Promise<PingStatusBatchResponse> {
  return requestJson<PingStatusBatchResponse>(
    `/api/pings/status?ping_ids=${pingIds.join(",")}`
  );
}

export async function simAnswerPing(
  pingId: number,
  items: Array<{ medicine_id: number; available: boolean }>
): Promise<void> {
  await requestJson(`/api/sim/pings/${pingId}/answer`, {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}

export async function pharmacyAnswerPing(
  token: string,
  pingId: number,
  items: Array<{ medicine_id: number; available: boolean }>
): Promise<void> {
  await requestJson(`/api/pharmacy/pings/${pingId}/answer`, {
    method: "POST",
    headers: { "X-Pharmacy-Token": token },
    body: JSON.stringify({ items }),
  });
}

export async function scanPrescription(file: File): Promise<PrescriptionScanResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/prescription/scan`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(body?.detail ?? `HTTP ${res.status}`, res.status);
  }
  return (await res.json()) as PrescriptionScanResponse;
}

export async function submitCrowdReport(payload: {
  pharmacy_id: number;
  medicine_id: number;
  found: boolean;
  session_id: string;
}): Promise<{ status_code: string; label: string; score: number | null; freshness_label: string }> {
  return requestJson("/api/reports/crowd", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function joinPharmacy(payload: {
  name: string;
  address: string;
  phone: string;
  lat: number;
  lng: number;
  license_number?: string;
  is_24h: boolean;
}): Promise<{ pharmacy_id: number; name: string; status: string; message: string }> {
  return requestJson("/api/pharmacies/join", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function adminListPharmacies(
  adminToken: string,
  status?: string
): Promise<AdminPharmacy[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return requestJson<AdminPharmacy[]>(`/api/admin/pharmacies${qs}`, {
    headers: { "X-Admin-Token": adminToken },
  });
}

export async function adminApprovePharmacy(
  adminToken: string,
  pharmacyId: number
): Promise<AdminApproveResponse> {
  return requestJson<AdminApproveResponse>(`/api/admin/pharmacies/${pharmacyId}/approve`, {
    method: "POST",
    headers: { "X-Admin-Token": adminToken },
  });
}

export async function adminRejectPharmacy(
  adminToken: string,
  pharmacyId: number
): Promise<AdminPharmacy> {
  return requestJson<AdminPharmacy>(`/api/admin/pharmacies/${pharmacyId}/reject`, {
    method: "POST",
    headers: { "X-Admin-Token": adminToken },
  });
}

export async function adminGetInsights(
  adminToken: string,
  days = 7
): Promise<DemandInsightsResponse> {
  return requestJson<DemandInsightsResponse>(`/api/admin/insights?days=${days}`, {
    headers: { "X-Admin-Token": adminToken },
  });
}

