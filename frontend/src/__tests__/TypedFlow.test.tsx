import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { I18nProvider } from "../i18n/I18nContext";
import { SearchStateProvider } from "../lib/SearchContext";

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

const MOCK_SEARCH_RESPONSE = {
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
      pharmacy_id: 1,
      name: "Gulshan 24/7 Seba Pharmacy",
      address: "House 12, Road 45, Gulshan-2",
      phone: "+8801700000101",
      lat: 23.7945,
      lng: 90.4158,
      distance_m: 270,
      is_24h: true,
      is_verified: true,
      is_reliable: false,
      open_now: true,
      today_hours: "24 hours",
      coverage_count: 3,
      direct_coverage_count: 3,
      total_requested: 3,
      covers_all: true,
      avg_confidence: 0.96,
      has_stale_items: false,
      medicines: MOCK_MEDS.map((m) => ({
        medicine_id: m.id,
        brand_name: m.brand_name,
        generic_name: m.generic_name,
        strength: m.strength,
        dosage_form: m.dosage_form,
        rx_required: m.rx_required,
        status_code: "likely_in_stock",
        label: "Likely in stock",
        score: 0.95,
        last_confirmed_at: new Date().toISOString(),
        freshness_label: "Confirmed 12 min ago",
        sources: ["owner_dashboard"],
        is_stale: false,
        covered_by_alternative: false,
        alternatives: [],
      })),
    },
  ],
};

function renderApp(initialLang: "en" | "bn" = "en") {
  return render(
    <I18nProvider initialLang={initialLang}>
      <SearchStateProvider>
        <MemoryRouter initialEntries={["/"]}>
          <AppRoutes />
        </MemoryRouter>
      </SearchStateProvider>
    </I18nProvider>
  );
}

describe("Typed patient flow (Phase A7)", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("lets a user load 3 medicines, confirm them, reach ranked results, and switch to Bangla", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/api/medicines/suggest")) {
        const q = new URL(url, "http://localhost").searchParams.get("q")?.toLowerCase() ?? "";
        const items = MOCK_MEDS.filter((m) => m.brand_name.toLowerCase().includes(q));
        return new Response(JSON.stringify({ query: q, items }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/api/search")) {
        return new Response(JSON.stringify(MOCK_SEARCH_RESPONSE), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response("Not found", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    const user = userEvent.setup();
    renderApp("en");

    // Load 3 demo medicines on Home
    await user.click(screen.getByRole("button", { name: /Load 3-medicine demo list/i }));
    await waitFor(() => {
      expect(screen.getByText("3 medicines selected")).toBeInTheDocument();
    });

    // Proceed to Confirm screen
    await user.click(screen.getByRole("button", { name: /Search nearby pharmacies/i }));
    expect(screen.getByText("Confirm your medicine list")).toBeInTheDocument();

    // Proceed to Results screen
    await user.click(screen.getByRole("button", { name: /Find nearby pharmacies/i }));
    await waitFor(() => {
      expect(screen.getByText("Gulshan 24/7 Seba Pharmacy")).toBeInTheDocument();
    });
    expect(screen.getByText("3 of 3 medicines")).toBeInTheDocument();
    expect(screen.getAllByText("Likely in stock").length).toBeGreaterThanOrEqual(3);

    // Language switch to Bangla
    await user.click(screen.getByRole("button", { name: /বাংলা/i }));
    expect(screen.getByText("কাছের ফার্মেসি")).toBeInTheDocument();
    expect(screen.getAllByText("সম্ভবত আছে").length).toBeGreaterThanOrEqual(3);
  });
});
