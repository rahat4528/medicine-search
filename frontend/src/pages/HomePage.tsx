import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, LocateFixed, Sparkles, Trash2, X } from "lucide-react";
import { MedicineSearchInput } from "../components/MedicineSearchInput";
import { useI18n } from "../i18n/I18nContext";
import { DEFAULT_CENTER, suggestMedicines } from "../lib/api";
import { useSearchState } from "../lib/SearchContext";

const RADIUS_OPTIONS = [1000, 3000, 5000, 10000];

export function HomePage() {
  const { t, formatNum } = useI18n();
  const navigate = useNavigate();
  const { medicines, addMedicine, removeMedicine, clearMedicines, filters, setFilters } =
    useSearchState();

  const [locating, setLocating] = useState(false);
  const [locationMessage, setLocationMessage] = useState<string | null>(null);
  const [demoLoading, setDemoLoading] = useState(false);

  const handleUseLocation = () => {
    if (!navigator.geolocation) {
      setFilters((prev) => ({
        ...prev,
        lat: DEFAULT_CENTER.lat,
        lng: DEFAULT_CENTER.lng,
        usingGps: false,
      }));
      setLocationMessage(t("home.locationFallback"));
      return;
    }

    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setFilters((prev) => ({
          ...prev,
          lat: Number(pos.coords.latitude.toFixed(5)),
          lng: Number(pos.coords.longitude.toFixed(5)),
          usingGps: true,
        }));
        setLocationMessage(t("home.locationUsingGps"));
        setLocating(false);
      },
      () => {
        setFilters((prev) => ({
          ...prev,
          lat: DEFAULT_CENTER.lat,
          lng: DEFAULT_CENTER.lng,
          usingGps: false,
        }));
        setLocationMessage(t("home.locationFallback"));
        setLocating(false);
      },
      { enableHighAccuracy: false, timeout: 6000 }
    );
  };

  const handleLoadDemo = async () => {
    setDemoLoading(true);
    try {
      const queries = ["Napa", "Sergel", "Azithrocin"];
      const lists = await Promise.all(queries.map((q) => suggestMedicines(q)));
      lists.forEach((items, idx) => {
        const target = items.find(
          (m) => m.brand_name.toLowerCase() === queries[idx].toLowerCase()
        ) ?? items[0];
        if (target) addMedicine(target);
      });
    } finally {
      setDemoLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-emerald-100 bg-gradient-to-br from-emerald-50 via-white to-slate-50 p-5 shadow-sm">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          {t("home.heroTitle")}
        </h1>
        <p className="mt-2 text-sm text-slate-600 sm:text-base">{t("home.heroDesc")}</p>

        <div className="mt-4">
          <MedicineSearchInput
            onSelect={addMedicine}
            selectedIds={medicines.map((m) => m.id)}
          />
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <button
            type="button"
            onClick={handleLoadDemo}
            disabled={demoLoading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-brand-200 bg-white px-3 py-2 text-xs font-semibold text-brand-800 shadow-sm transition hover:bg-brand-50 disabled:opacity-60"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {t("home.quickDemo")}
          </button>

          {medicines.length > 0 && (
            <button
              type="button"
              onClick={clearMedicines}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-rose-700"
            >
              <Trash2 className="h-3.5 w-3.5" />
              {t("home.clearList")}
            </button>
          )}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-slate-900">
            {t("home.selectedCount", { count: medicines.length })}
          </h2>
          {medicines.length > 0 && (
            <button
              type="button"
              onClick={() => navigate("/confirm")}
              className="text-sm font-semibold text-brand-700 hover:underline"
            >
              {t("home.reviewList")}
            </button>
          )}
        </div>

        {medicines.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">{t("home.emptyBasketHint")}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {medicines.map((med) => (
              <li
                key={med.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">{med.brand_name}</span>
                    <span className="text-xs text-slate-600">
                      {med.strength} · {med.dosage_form}
                    </span>
                    {med.rx_required && (
                      <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800">
                        {t("home.rxBadge")}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500">{med.generic_name}</p>
                </div>
                <button
                  type="button"
                  onClick={() => removeMedicine(med.id)}
                  aria-label={`${t("confirm.remove")} ${med.brand_name}`}
                  className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-50 hover:text-rose-700"
                >
                  <X className="h-4 w-4" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-sm font-bold text-slate-900">{t("home.locationLabel")}</div>
            <div className="text-xs text-slate-500">
              {formatNum(filters.lat.toFixed(4))}, {formatNum(filters.lng.toFixed(4))}
            </div>
          </div>
          <button
            type="button"
            onClick={handleUseLocation}
            disabled={locating}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-60"
          >
            <LocateFixed className="h-4 w-4 text-brand-700" />
            {locating ? t("home.locating") : t("home.useMyLocation")}
          </button>
        </div>

        {locationMessage && (
          <p className="rounded-lg bg-slate-100 px-3 py-2 text-xs text-slate-700">
            {locationMessage}
          </p>
        )}

        <div>
          <div className="mb-2 text-sm font-bold text-slate-900">{t("home.radiusLabel")}</div>
          <div className="grid grid-cols-4 gap-2">
            {RADIUS_OPTIONS.map((r) => {
              const active = filters.radius_m === r;
              return (
                <button
                  key={r}
                  type="button"
                  onClick={() => setFilters((prev) => ({ ...prev, radius_m: r }))}
                  className={`min-h-[44px] rounded-xl border px-3 py-2 text-sm font-semibold transition ${
                    active
                      ? "border-brand-700 bg-brand-700 text-white shadow-sm"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {t("home.radiusKm", { km: r / 1000 })}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-3">
          <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 px-3 py-2 text-sm">
            <input
              type="checkbox"
              checked={filters.open_now_only}
              onChange={(e) =>
                setFilters((prev) => ({ ...prev, open_now_only: e.target.checked }))
              }
              className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-600"
            />
            <span className="font-medium text-slate-800">{t("home.openNowOnly")}</span>
          </label>

          <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 px-3 py-2 text-sm">
            <input
              type="checkbox"
              checked={filters.only_24h}
              onChange={(e) =>
                setFilters((prev) => ({ ...prev, only_24h: e.target.checked }))
              }
              className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-600"
            />
            <span className="font-medium text-slate-800">{t("home.only24h")}</span>
          </label>

          <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 rounded-xl border border-slate-200 px-3 py-2 text-sm">
            <input
              type="checkbox"
              checked={filters.include_alternatives}
              onChange={(e) =>
                setFilters((prev) => ({ ...prev, include_alternatives: e.target.checked }))
              }
              className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-600"
            />
            <span className="font-medium text-slate-800">{t("home.includeAlternatives")}</span>
          </label>
        </div>

        <button
          type="button"
          disabled={medicines.length === 0}
          onClick={() => navigate("/confirm")}
          className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-brand-700 px-5 py-3 text-base font-bold text-white shadow-sm transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          <span>{t("home.searchNow")}</span>
          <ArrowRight className="h-5 w-5" />
        </button>
      </section>
    </div>
  );
}
