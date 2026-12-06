import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  BookmarkCheck,
  Clock,
  Info,
  List,
  Map as MapIcon,
  MapPin,
  Navigation,
  Phone,
  Radio,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { HoldModal } from "../components/HoldModal";
import { PharmacyMap } from "../components/PharmacyMap";
import { StatusBadge } from "../components/StatusBadge";
import { useI18n } from "../i18n/I18nContext";
import { getPingStatuses, searchPharmacies, verifyNowPings } from "../lib/api";
import { useSearchState } from "../lib/SearchContext";
import type { SearchResponse } from "../lib/types";

export function ResultsPage() {
  const { t, formatNum } = useI18n();
  const navigate = useNavigate();
  const { medicines, filters, lastSearch, setLastSearch } = useSearchState();

  const [tab, setTab] = useState<"list" | "map">("list");
  const [data, setData] = useState<SearchResponse | null>(lastSearch);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [holdTarget, setHoldTarget] = useState<{
    pharmacyId: number;
    pharmacyName: string;
    medicineIds: number[];
    medicineNames: string[];
  } | null>(null);
  const [activePingIds, setActivePingIds] = useState<number[]>([]);
  const [waitingPharmacyIds, setWaitingPharmacyIds] = useState<number[]>([]);
  const [verifyNotice, setVerifyNotice] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  const runSearch = useCallback(async () => {
    if (medicines.length === 0) return;
    setLoading(true);
    setError(null);
    try {
      const resp = await searchPharmacies(
        medicines.map((m) => m.id),
        filters
      );
      setData(resp);
      setLastSearch(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  }, [medicines, filters, setLastSearch, t]);

  useEffect(() => {
    if (medicines.length > 0) {
      void runSearch();
    }
  }, [runSearch, medicines.length]);

  useEffect(() => {
    if (activePingIds.length === 0) return;
    let cancelled = false;
    const startedAt = Date.now();

    const timer = window.setInterval(async () => {
      if (Date.now() - startedAt > 120_000) {
        window.clearInterval(timer);
        setActivePingIds([]);
        setWaitingPharmacyIds([]);
        return;
      }
      try {
        const batch = await getPingStatuses(activePingIds);
        if (cancelled) return;
        const stillWaiting = batch.pings
          .filter((p) => p.status === "pending")
          .map((p) => p.pharmacy_id);
        const anyAnswered = batch.pings.some((p) => p.status === "answered");
        if (anyAnswered) {
          await runSearch();
          setVerifyNotice(t("results.replyReceived"));
        }
        if (stillWaiting.length === 0 || batch.all_answered) {
          setActivePingIds([]);
          setWaitingPharmacyIds([]);
        } else {
          setWaitingPharmacyIds(stillWaiting);
        }
      } catch {
        // retry on next 3s tick
      }
    }, 3000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [activePingIds, runSearch, t]);

  const staleTargets = (data?.results ?? [])
    .filter((p) => p.open_now && (p.has_stale_items || !p.covers_all))
    .sort((a, b) => Number(b.has_stale_items) - Number(a.has_stale_items))
    .slice(0, 3);

  const handleVerifyNow = async () => {
    if (staleTargets.length === 0 || medicines.length === 0) return;
    setVerifying(true);
    setVerifyNotice(null);
    try {
      const resp = await verifyNowPings(
        staleTargets.map((p) => p.pharmacy_id),
        medicines.map((m) => m.id)
      );
      setActivePingIds(resp.ping_ids);
      setWaitingPharmacyIds(resp.pinged_pharmacy_ids);
    } finally {
      setVerifying(false);
    }
  };

  const formatDist = (meters: number) => {
    if (meters < 1000) {
      return t("results.distanceMeters", { m: Math.round(meters) });
    }
    return t("results.distanceKm", { km: formatNum((meters / 1000).toFixed(1)) });
  };

  if (medicines.length === 0 && !data) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm space-y-3">
        <p className="text-sm text-slate-600">{t("home.emptyBasketHint")}</p>
        <Link
          to="/"
          className="inline-flex min-h-[44px] items-center rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white"
        >
          {t("confirm.backHome")}
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">{t("results.title")}</h1>
          <p className="text-xs text-slate-600 sm:text-sm">{t("results.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/confirm"
            className="inline-flex min-h-[42px] items-center rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            {t("results.editList")}
          </Link>
          <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5">
            <button
              type="button"
              onClick={() => setTab("list")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-semibold ${
                tab === "list" ? "bg-white text-brand-800 shadow-sm" : "text-slate-600"
              }`}
            >
              <List className="h-4 w-4" />
              {t("results.listTab")}
            </button>
            <button
              type="button"
              onClick={() => setTab("map")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-semibold ${
                tab === "map" ? "bg-white text-brand-800 shadow-sm" : "text-slate-600"
              }`}
            >
              <MapIcon className="h-4 w-4" />
              {t("results.mapTab")}
            </button>
          </div>
        </div>
      </div>

      {loading && (
        <div className="space-y-3" aria-busy="true">
          <div className="text-sm font-medium text-slate-600">{t("results.loading")}</div>
          {[1, 2, 3].map((k) => (
            <div
              key={k}
              className="h-36 animate-pulse rounded-2xl border border-slate-200 bg-white p-4"
            />
          ))}
        </div>
      )}

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-rose-900 space-y-2">
          <div className="font-bold">{t("results.errorTitle")}</div>
          <p className="text-sm">{error}</p>
          <button
            type="button"
            onClick={() => void runSearch()}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-rose-700 px-4 py-2 text-sm font-semibold text-white"
          >
            <RefreshCw className="h-4 w-4" />
            {t("results.retry")}
          </button>
        </div>
      )}

      {!loading && data && staleTargets.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4">
          <div className="text-xs font-medium text-amber-950 sm:text-sm">
            {t("results.verifyNowHint", { count: staleTargets.length })}
          </div>
          <button
            type="button"
            disabled={verifying || waitingPharmacyIds.length > 0}
            onClick={() => void handleVerifyNow()}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-amber-700 disabled:opacity-60"
          >
            <Radio className="h-4 w-4" />
            {waitingPharmacyIds.length > 0 ? t("results.waitingReply") : t("results.verifyNow")}
          </button>
        </div>
      )}

      {verifyNotice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-900">
          {verifyNotice}
        </div>
      )}

      {!loading && data?.best_split && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50 p-4 text-indigo-950 shadow-sm space-y-2">
          <div className="flex items-center gap-2 font-bold">
            <Sparkles className="h-4 w-4 text-indigo-700" />
            <span>{t("results.bestSplitTitle")}</span>
          </div>
          <p className="text-sm">{data.best_split.explanation}</p>
          <div className="grid gap-2 sm:grid-cols-2">
            {data.best_split.stops.map((stop) => (
              <div
                key={stop.pharmacy_id}
                className="rounded-xl border border-indigo-100 bg-white p-3 text-xs"
              >
                <div className="font-bold text-slate-900">{stop.name}</div>
                <div className="text-slate-600">
                  {formatDist(stop.distance_m)} · {stop.covered_medicine_names.join(", ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {!loading && data && data.results.length === 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm space-y-2">
          <div className="text-base font-bold text-slate-900">{t("results.emptyTitle")}</div>
          <p className="text-sm text-slate-600">{t("results.emptyDesc")}</p>
        </div>
      )}

      {!loading && data && data.results.length > 0 && tab === "map" && (
        <PharmacyMap
          center={data.center}
          results={data.results}
          onSelectPharmacy={(id) => navigate(`/pharmacy/${id}`)}
        />
      )}

      {!loading && data && data.results.length > 0 && tab === "list" && (
        <ul className="space-y-4">
          {data.results.map((pharm) => {
            const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${pharm.lat},${pharm.lng}`;
            return (
              <li
                key={pharm.pharmacy_id}
                className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-lg font-bold text-slate-900">{pharm.name}</h2>
                      {pharm.is_verified && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-800">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          {t("results.verified")}
                        </span>
                      )}
                      {pharm.is_reliable && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                          {t("results.reliable")}
                        </span>
                      )}
                      {pharm.is_24h && (
                        <span className="rounded-full bg-purple-50 px-2 py-0.5 text-xs font-semibold text-purple-800">
                          {t("results.is24h")}
                        </span>
                      )}
                    </div>
                    <p className="flex items-center gap-1.5 text-xs text-slate-600">
                      <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span>
                        {pharm.address} · <strong>{formatDist(pharm.distance_m)}</strong>
                      </span>
                    </p>
                  </div>

                  <div className="flex flex-col items-end gap-1">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold ${
                        pharm.open_now
                          ? "bg-emerald-100 text-emerald-900"
                          : "bg-rose-100 text-rose-900"
                      }`}
                    >
                      <Clock className="h-3.5 w-3.5" />
                      {pharm.open_now ? t("results.openNow") : t("results.closedNow")}
                    </span>
                    <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-bold text-slate-800">
                      {t("results.coverage", {
                        covered: pharm.coverage_count,
                        total: pharm.total_requested,
                      })}
                    </span>
                  </div>
                </div>

                {waitingPharmacyIds.includes(pharm.pharmacy_id) && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900">
                    {t("results.waitingReply")}
                  </div>
                )}

                <ul className="divide-y divide-slate-100 rounded-xl border border-slate-100 bg-slate-50 px-3">
                  {pharm.medicines.map((m) => (
                    <li key={m.medicine_id} className="py-2.5 space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="text-sm font-semibold text-slate-900">
                            {m.brand_name}
                          </span>{" "}
                          <span className="text-xs text-slate-600">
                            {m.strength} · {m.dosage_form}
                          </span>
                          {m.rx_required && (
                            <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800">
                              {t("home.rxBadge")}
                            </span>
                          )}
                        </div>
                        <StatusBadge statusCode={m.status_code} />
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                        <span>{m.freshness_label}</span>
                        {m.sources.length > 0 && (
                          <span>
                            {t("results.sourcesPrefix")}{" "}
                            {m.sources.map((s) => t(`sources.${s}`)).join(", ")}
                          </span>
                        )}
                      </div>
                      {m.alternatives.length > 0 && (
                        <div className="rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-xs text-sky-900">
                          <span className="font-semibold">
                            {m.alternatives.map((a) => `${a.brand_name} (${a.strength})`).join(", ")}
                          </span>{" "}
                          — {t("results.alternativeLabel")}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>

                <div className="grid grid-cols-2 gap-2 pt-1 sm:grid-cols-4">
                  <a
                    href={`tel:${pharm.phone}`}
                    className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    <Phone className="h-4 w-4 text-brand-700" />
                    {t("results.call")}
                  </a>
                  <a
                    href={directionsUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    <Navigation className="h-4 w-4 text-brand-700" />
                    {t("results.directions")}
                  </a>
                  <button
                    type="button"
                    onClick={() =>
                      setHoldTarget({
                        pharmacyId: pharm.pharmacy_id,
                        pharmacyName: pharm.name,
                        medicineIds: pharm.medicines.map((m) => m.medicine_id),
                        medicineNames: pharm.medicines.map((m) => `${m.brand_name} ${m.strength}`),
                      })
                    }
                    className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-brand-600 bg-brand-50 px-3 py-2 text-sm font-semibold text-brand-800 hover:bg-brand-100"
                  >
                    <BookmarkCheck className="h-4 w-4" />
                    {t("hold.button")}
                  </button>
                  <Link
                    to={`/pharmacy/${pharm.pharmacy_id}`}
                    className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl bg-brand-700 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-800"
                  >
                    <Info className="h-4 w-4" />
                    {t("results.details")}
                  </Link>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {holdTarget && (
        <HoldModal
          pharmacyId={holdTarget.pharmacyId}
          pharmacyName={holdTarget.pharmacyName}
          medicineIds={holdTarget.medicineIds}
          medicineNames={holdTarget.medicineNames}
          onClose={() => setHoldTarget(null)}
          onCreated={(holdId) => {
            setHoldTarget(null);
            navigate(`/holds/${holdId}`);
          }}
        />
      )}
    </div>
  );
}
