import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { I18nProvider } from "../i18n/I18nContext";
import bnDict from "../i18n/bn.json";
import enDict from "../i18n/en.json";
import { SearchStateProvider } from "../lib/SearchContext";

function collectLeafKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  const keys: string[] = [];
  for (const [k, v] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === "object" && !Array.isArray(v)) {
      keys.push(...collectLeafKeys(v as Record<string, unknown>, full));
    } else {
      keys.push(full);
    }
  }
  return keys.sort();
}

const MOCK_MEDS = [
  {
    id: 1,
    brand_name: "Napa",
    generic_name: "Paracetamol",
    strength: "500 mg",
    dosage_form: "Tablet",
    company: "Beximco",
    rx_required: false,
  },
  {
    id: 11,
    brand_name: "Sergel",
    generic_name: "Esomeprazole",
    strength: "20 mg",
    dosage_form: "Capsule",
    company: "Healthcare",
    rx_required: false,
  },
  {
    id: 33,
    brand_name: "Azithrocin",
    generic_name: "Azithromycin",
    strength: "500 mg",
    dosage_form: "Tablet",
    company: "Beximco",
    rx_required: true,
  },
];

const MOCK_SEARCH_STALE = {
  center: { lat: 23.7925, lng: 90.4143 },
  radius_m: 3000,
  distance_backend: "haversine",
  total_results: 1,
  page: 1,
  page_size: 30,
  notice: "Availability may be outdated. Please confirm with the pharmacy.",
  emergency_notice: "In an emergency call 999 or go to the nearest hospital.",
  best_split: null,
  results: [
    {
      pharmacy_id: 4,
      name: "Gulshan-1 Circle Pharma",
      address: "Road 136, Gulshan-1",
      phone: "+8801700000104",
      lat: 23.781,
      lng: 90.4165,
      distance_m: 1290,
      is_24h: false,
      is_verified: true,
      is_reliable: false,
      open_now: true,
      today_hours: "09:00-23:00",
      coverage_count: 2,
      direct_coverage_count: 2,
      total_requested: 3,
      covers_all: false,
      avg_confidence: 0.45,
      has_stale_items: true,
      medicines: MOCK_MEDS.map((m) => ({
        medicine_id: m.id,
        brand_name: m.brand_name,
        generic_name: m.generic_name,
        strength: m.strength,
        dosage_form: m.dosage_form,
        rx_required: m.rx_required,
        status_code: "unconfirmed",
        label: "Unconfirmed",
        score: 0.45,
        last_confirmed_at: new Date().toISOString(),
        freshness_label: "Not updated today",
        sources: ["crowd"],
        is_stale: true,
        covered_by_alternative: false,
        alternatives: [],
      })),
    },
  ],
};

function renderRoute(path: string, lang: "en" | "bn" = "en") {
  return render(
    <I18nProvider initialLang={lang}>
      <SearchStateProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </SearchStateProvider>
    </I18nProvider>
  );
}

describe("i18n parity, Confirm list, Hold flow, and Verify now", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("has 100% key parity between en.json and bn.json", () => {
    const enKeys = collectLeafKeys(enDict as unknown as Record<string, unknown>);
    const bnKeys = collectLeafKeys(bnDict as unknown as Record<string, unknown>);
    expect(enKeys).toEqual(bnKeys);
  });

  it("supports confirm list editing, verify-now ping, and hold request submission", async () => {
    const holdCreated = {
      id: 42,
      pharmacy_id: 4,
      pharmacy_name: "Gulshan-1 Circle Pharma",
      pharmacy_phone: "+8801700000104",
      pharmacy_address: "Road 136, Gulshan-1",
      pharmacy_lat: 23.781,
      pharmacy_lng: 90.4165,
      medicine_ids: [1, 11, 33],
      medicines: MOCK_MEDS,
      patient_first_name: "Rahim",
      has_phone: false,
      status: "pending",
      notice: "Request to hold. The pharmacy will confirm.",
      created_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 30 * 60000).toISOString(),
      responded_at: null,
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/medicines/suggest")) {
        const q = new URL(url, "http://localhost").searchParams.get("q")?.toLowerCase() ?? "";
        const items = MOCK_MEDS.filter((m) => m.brand_name.toLowerCase().includes(q));
        return new Response(JSON.stringify({ query: q, items }), { status: 200 });
      }
      if (url.includes("/api/search")) {
        return new Response(JSON.stringify(MOCK_SEARCH_STALE), { status: 200 });
      }
      if (url.includes("/api/pings/verify")) {
        return new Response(
          JSON.stringify({ ping_ids: [9], pinged_pharmacy_ids: [4], skipped_cooldown_ids: [] }),
          { status: 200 }
        );
      }
      if (url.includes("/api/holds") && !url.includes("/42")) {
        return new Response(JSON.stringify(holdCreated), { status: 200 });
      }
      if (url.includes("/api/holds/42")) {
        return new Response(JSON.stringify(holdCreated), { status: 200 });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    const user = userEvent.setup();
    renderRoute("/", "en");

    // Load 3 medicines and review on Confirm page
    await user.click(screen.getByRole("button", { name: /Load 3-medicine demo list/i }));
    await waitFor(() => expect(screen.getByText("3 medicines selected")).toBeInTheDocument());
    await user.click(screen.getByRole("button", { name: /Search nearby pharmacies/i }));

    // Confirm page shows Rx warning because Azithrocin is rx_required
    expect(screen.getByText(/Prescription required/i)).toBeInTheDocument();

    // Remove Sergel then proceed to Results
    const removeButtons = screen.getAllByRole("button", { name: /Remove/i });
    await user.click(removeButtons[1]);
    await user.click(screen.getByRole("button", { name: /Find nearby pharmacies/i }));

    await waitFor(() => {
      expect(screen.getByText("Gulshan-1 Circle Pharma")).toBeInTheDocument();
    });

    // Verify now triggers ping
    await user.click(screen.getByRole("button", { name: /Verify now/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/Waiting for pharmacy reply/i).length).toBeGreaterThanOrEqual(1);
    });

    // Open Hold modal and submit hold request
    await user.click(screen.getByRole("button", { name: /^Hold$/i }));
    expect(screen.getAllByText(/Request to hold\. The pharmacy will confirm\./i).length).toBeGreaterThanOrEqual(1);
    const inputs = screen.getAllByRole("textbox");
    await user.type(inputs[0], "Rahim");
    await user.click(screen.getByRole("button", { name: /Send hold request/i }));

    await waitFor(() => {
      expect(screen.getByText("Hold Request Status")).toBeInTheDocument();
    });
  });

  it("renders Privacy and Join pages cleanly in both English and Bangla", async () => {
    const user = userEvent.setup();
    renderRoute("/privacy", "bn");
    expect(screen.getByText("গোপনীয়তা ও সততার প্রতিশ্রুতি")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /^EN$/i }));
    expect(screen.getByText("Privacy & Honesty Promise")).toBeInTheDocument();
  });
});
