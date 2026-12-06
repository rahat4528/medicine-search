import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Check, Clock, FileSpreadsheet, KeyRound, LogOut, Search } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import {
  getPharmacyDashboard,
  pharmacyAnswerPing,
  respondHoldFromDashboard,
  updatePharmacyHours,
  updatePharmacyStock,
  uploadPharmacyBulkCsv,
} from "../lib/api";
import type { BulkCsvResponse, PharmacyDashboard, StockStatus } from "../lib/types";

const TOKEN_STORAGE_KEY = "ok_pharmacy_token";
const DAY_ORDER = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function DashboardPage() {
  const { t } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();

  const [token, setToken] = useState<string>(() => {
    const urlTok = searchParams.get("token");
    if (urlTok) return urlTok;
    try {
      return localStorage.getItem(TOKEN_STORAGE_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [tokenInput, setTokenInput] = useState(token);
  const [dashboard, setDashboard] = useState<PharmacyDashboard | null>(null);
  const [medQuery, setMedQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMedId, setSavedMedId] = useState<number | null>(null);

  const [edit24h, setEdit24h] = useState(false);
  const [editHours, setEditHours] = useState<Record<string, string>>({});
  const [hoursSavedMsg, setHoursSavedMsg] = useState<string | null>(null);

  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvPreview, setCsvPreview] = useState<BulkCsvResponse | null>(null);
  const [csvMessage, setCsvMessage] = useState<string | null>(null);

  const loadDashboard = useCallback(
    async (activeToken: string, query = "") => {
      if (!activeToken.trim()) return;
      setLoading(true);
      setError(null);
      try {
        const data = await getPharmacyDashboard(activeToken.trim(), query);
        setDashboard(data);
        setEdit24h(data.is_24h);
        setEditHours(data.opening_hours);
        try {
          localStorage.setItem(TOKEN_STORAGE_KEY, activeToken.trim());
        } catch {
          // ignore
        }
      } catch (err) {
        setDashboard(null);
        setError(err instanceof Error ? err.message : t("common.error"));
      } finally {
        setLoading(false);
      }
    },
    [t]
  );

  useEffect(() => {
    const urlTok = searchParams.get("token");
    if (urlTok && urlTok !== token) {
      setToken(urlTok);
      setTokenInput(urlTok);
    }
  }, [searchParams, token]);

  useEffect(() => {
    if (token) {
      const timer = window.setTimeout(() => {
        void loadDashboard(token, medQuery);
      }, 150);
      return () => window.clearTimeout(timer);
    }
  }, [token, medQuery, loadDashboard]);

  const handleLoginSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setToken(tokenInput.trim());
  };

  const handleLogout = () => {
    setToken("");
    setTokenInput("");
    setDashboard(null);
    setSearchParams({});
    try {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // ignore
    }
  };

  const handleStockTap = async (medicineId: number, status: StockStatus) => {
    if (!token || !dashboard) return;
    setDashboard({
      ...dashboard,
      medicines: dashboard.medicines.map((m) =>
        m.medicine_id === medicineId
          ? { ...m, latest_status: status, freshness_label: "Confirmed just now" }
          : m
      ),
    });
    await updatePharmacyStock(token, medicineId, status);
    setSavedMedId(medicineId);
    window.setTimeout(() => setSavedMedId((prev) => (prev === medicineId ? null : prev)), 1500);
  };

  const handleSaveHours = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setHoursSavedMsg(null);
    const updated = await updatePharmacyHours(token, edit24h, editHours);
    setDashboard(updated);
    setHoursSavedMsg(t("dashboard.hoursSaved"));
  };

  const handleCsv = async (apply: boolean) => {
    if (!token || !csvFile) return;
    setCsvMessage(null);
    const res = await uploadPharmacyBulkCsv(token, csvFile, apply);
    setCsvPreview(res);
    if (apply) {
      setCsvMessage(t("dashboard.csvApplied", { count: res.applied_count }));
      void loadDashboard(token, medQuery);
    }
  };

  if (!dashboard) {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center gap-2.5">
          <KeyRound className="h-6 w-6 text-brand-700" />
          <div>
            <h1 className="text-xl font-bold text-slate-900">{t("dashboard.title")}</h1>
            <p className="text-xs text-slate-600">{t("dashboard.subtitle")}</p>
          </div>
        </div>

        <form onSubmit={handleLoginSubmit} className="space-y-3">
          <label className="block text-sm font-semibold text-slate-800">
            {t("dashboard.tokenLabel")}
          </label>
          <input
            type="text"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder={t("dashboard.tokenPlaceholder")}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-3 text-sm focus:border-brand-600 focus:outline-none"
          />
          {error && <p className="text-sm font-medium text-rose-700">{error}</p>}
          <button
            type="submit"
            disabled={loading || !tokenInput.trim()}
            className="min-h-[46px] w-full rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-brand-800 disabled:bg-slate-300"
          >
            {loading ? t("common.loading") : t("dashboard.unlock")}
          </button>
        </form>

        <div className="border-t border-slate-100 pt-3 space-y-2">
          <p className="text-xs font-medium text-slate-500">{t("dashboard.demoQuickLogin")}</p>
          <div className="flex flex-wrap gap-2">
            {["demo-pharmacy-1", "demo-pharmacy-2", "demo-pharmacy-4"].map((tok) => (
              <button
                key={tok}
                type="button"
                onClick={() => {
                  setTokenInput(tok);
                  setToken(tok);
                }}
                className="rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-800 hover:bg-brand-100"
              >
                {tok}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{dashboard.name}</h1>
          <p className="text-xs text-slate-600">{dashboard.address}</p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <LogOut className="h-3.5 w-3.5" />
          {t("dashboard.logout")}
        </button>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="relative flex items-center">
          <Search className="pointer-events-none absolute left-3.5 h-4 w-4 text-slate-400" />
          <input
            type="search"
            value={medQuery}
            onChange={(e) => setMedQuery(e.target.value)}
            placeholder={t("dashboard.searchMeds")}
            className="w-full rounded-xl border border-slate-300 py-2.5 pl-10 pr-4 text-sm focus:border-brand-600 focus:outline-none"
          />
        </div>

        <ul className="divide-y divide-slate-100">
          {dashboard.medicines.map((m) => (
            <li
              key={m.medicine_id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-900">{m.brand_name}</span>
                  <span className="text-xs text-slate-600">
                    {m.strength} · {m.dosage_form}
                  </span>
                  {savedMedId === m.medicine_id && (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                      <Check className="h-3 w-3" />
                      {t("dashboard.saved")}
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-500">
                  {m.generic_name} · {m.freshness_label}
                </p>
              </div>

              <div className="grid grid-cols-3 gap-1.5">
                {(
                  [
                    ["in_stock", t("dashboard.inStock"), "emerald"],
                    ["low", t("dashboard.low"), "amber"],
                    ["out_of_stock", t("dashboard.out"), "rose"],
                  ] as const
                ).map(([val, label, tone]) => {
                  const active = m.latest_status === val;
                  const activeCls =
                    tone === "emerald"
                      ? "bg-emerald-700 text-white border-emerald-700"
                      : tone === "amber"
                        ? "bg-amber-600 text-white border-amber-600"
                        : "bg-rose-700 text-white border-rose-700";
                  return (
                    <button
                      key={val}
                      type="button"
                      onClick={() => void handleStockTap(m.medicine_id, val)}
                      className={`min-h-[42px] rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                        active
                          ? activeCls
                          : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">{t("dashboard.pendingHolds")}</h2>
          {dashboard.pending_holds.length === 0 ? (
            <p className="text-xs text-slate-500">{t("dashboard.nonePending")}</p>
          ) : (
            <ul className="space-y-2.5">
              {dashboard.pending_holds.map((h) => (
                <li key={h.id} className="rounded-xl border border-amber-200 bg-amber-50 p-3 space-y-2">
                  <div className="text-sm font-bold text-slate-900">
                    {h.patient_first_name} — {h.medicine_names.join(", ")}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        void respondHoldFromDashboard(token, h.id, "accept").then(() =>
                          loadDashboard(token, medQuery)
                        )
                      }
                      className="min-h-[38px] flex-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-bold text-white"
                    >
                      {t("sim.accept")}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void respondHoldFromDashboard(token, h.id, "decline").then(() =>
                          loadDashboard(token, medQuery)
                        )
                      }
                      className="min-h-[38px] flex-1 rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-bold text-rose-700"
                    >
                      {t("sim.decline")}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-bold text-slate-900">{t("dashboard.pendingPings")}</h2>
          {dashboard.pending_pings.length === 0 ? (
            <p className="text-xs text-slate-500">{t("dashboard.nonePending")}</p>
          ) : (
            <ul className="space-y-2">
              {dashboard.pending_pings.map((p) => (
                <li key={p.id} className="rounded-xl border border-sky-200 bg-sky-50 p-3 space-y-2">
                  <div className="text-xs font-semibold text-slate-800">
                    {p.medicine_names.join(", ")}
                  </div>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        void pharmacyAnswerPing(
                          token,
                          p.id,
                          p.medicine_ids.map((mid) => ({ medicine_id: mid, available: true }))
                        ).then(() => loadDashboard(token, medQuery))
                      }
                      className="min-h-[36px] flex-1 rounded-lg bg-emerald-700 px-2.5 py-1 text-xs font-bold text-white"
                    >
                      {t("sim.yes")}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void pharmacyAnswerPing(
                          token,
                          p.id,
                          p.medicine_ids.map((mid) => ({ medicine_id: mid, available: false }))
                        ).then(() => loadDashboard(token, medQuery))
                      }
                      className="min-h-[36px] flex-1 rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-xs font-bold text-rose-700"
                    >
                      {t("sim.no")}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <form
          onSubmit={handleSaveHours}
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
        >
          <div className="flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Clock className="h-4 w-4 text-brand-700" />
              {t("dashboard.hoursTitle")}
            </h2>
            <label className="inline-flex items-center gap-2 text-xs font-semibold">
              <input
                type="checkbox"
                checked={edit24h}
                onChange={(e) => setEdit24h(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand-700"
              />
              {t("dashboard.is24hToggle")}
            </label>
          </div>

          <div className="space-y-2">
            {DAY_ORDER.map((day) => (
              <div key={day} className="flex items-center justify-between gap-2 text-xs">
                <span className="w-24 font-medium text-slate-700">{t(`days.${day}`)}</span>
                <input
                  type="text"
                  value={editHours[day] ?? "09:00-23:00"}
                  disabled={edit24h}
                  onChange={(e) =>
                    setEditHours((prev) => ({ ...prev, [day]: e.target.value }))
                  }
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs disabled:bg-slate-100"
                />
              </div>
            ))}
          </div>

          {hoursSavedMsg && (
            <p className="text-xs font-semibold text-emerald-700">{hoursSavedMsg}</p>
          )}
          <button
            type="submit"
            className="min-h-[44px] w-full rounded-xl bg-brand-700 px-4 py-2 text-sm font-bold text-white hover:bg-brand-800"
          >
            {t("dashboard.saveHours")}
          </button>
        </form>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <FileSpreadsheet className="h-4 w-4 text-brand-700" />
            {t("dashboard.csvTitle")}
          </h2>
          <p className="text-xs text-slate-600">{t("dashboard.csvHint")}</p>

          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(e) => {
              setCsvFile(e.target.files?.[0] ?? null);
              setCsvPreview(null);
              setCsvMessage(null);
            }}
            className="block w-full text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-brand-800"
          />

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!csvFile}
              onClick={() => void handleCsv(false)}
              className="min-h-[42px] rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              {t("dashboard.previewCsv")}
            </button>
            {csvPreview && csvPreview.matched.length > 0 && !csvPreview.applied && (
              <button
                type="button"
                onClick={() => void handleCsv(true)}
                className="min-h-[42px] rounded-xl bg-brand-700 px-4 py-2 text-xs font-bold text-white hover:bg-brand-800"
              >
                {t("dashboard.applyCsv", { count: csvPreview.matched.length })}
              </button>
            )}
          </div>

          {csvMessage && <p className="text-xs font-semibold text-emerald-700">{csvMessage}</p>}

          {csvPreview && (
            <div className="space-y-2 rounded-xl bg-slate-50 p-3 text-xs">
              <div className="flex gap-4 font-semibold">
                <span className="text-emerald-800">
                  {t("dashboard.matchedCount", { count: csvPreview.matched.length })}
                </span>
                <span className="text-rose-800">
                  {t("dashboard.unmatchedCount", { count: csvPreview.unmatched.length })}
                </span>
              </div>
              {csvPreview.unmatched.length > 0 && (
                <ul className="list-disc pl-4 text-rose-700">
                  {csvPreview.unmatched.slice(0, 5).map((u) => (
                    <li key={u.row_number}>
                      Row {u.row_number}: {u.raw_medicine} ({u.reason})
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
