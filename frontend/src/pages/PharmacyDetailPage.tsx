import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BookmarkCheck,
  Clock,
  MapPin,
  Navigation,
  Phone,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { HoldModal } from "../components/HoldModal";
import { StatusBadge } from "../components/StatusBadge";
import { useI18n } from "../i18n/I18nContext";
import { getPharmacyDetail, submitCrowdReport } from "../lib/api";
import { useSearchState } from "../lib/SearchContext";
import { getOrCreateSessionId } from "../lib/session";
import type { PharmacyDetail } from "../lib/types";

const DAY_ORDER = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function PharmacyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { t } = useI18n();
  const { medicines } = useSearchState();
  const [detail, setDetail] = useState<PharmacyDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reportNotice, setReportNotice] = useState<string | null>(null);
  const [showHold, setShowHold] = useState(false);

  const loadDetail = useCallback(async () => {
    const pharmacyId = Number(id);
    if (!pharmacyId) {
      setError(t("detail.notFound"));
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const resp = await getPharmacyDetail(
        pharmacyId,
        medicines.map((m) => m.id)
      );
      setDetail(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("detail.notFound"));
    } finally {
      setLoading(false);
    }
  }, [id, medicines, t]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleCrowdReport = async (medicineId: number, found: boolean) => {
    if (!detail) return;
    setReportNotice(null);
    try {
      await submitCrowdReport({
        pharmacy_id: detail.pharmacy_id,
        medicine_id: medicineId,
        found,
        session_id: getOrCreateSessionId(),
      });
      setReportNotice(t("detail.reportThanks"));
      await loadDetail();
    } catch (err) {
      setReportNotice(err instanceof Error ? err.message : t("common.error"));
    }
  };

  if (loading) {
    return (
      <div className="space-y-3">
        <div className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white" />
        <div className="h-48 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center space-y-3">
        <p className="font-semibold text-rose-900">{error ?? t("detail.notFound")}</p>
        <Link
          to="/results"
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white"
        >
          <ArrowLeft className="h-4 w-4" />
          {t("detail.backToResults")}
        </Link>
      </div>
    );
  }

  const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${detail.lat},${detail.lng}`;

  return (
    <div className="space-y-5">
      <Link
        to="/results"
        className="inline-flex min-h-[40px] items-center gap-1.5 text-sm font-semibold text-brand-800 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        {t("detail.backToResults")}
      </Link>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">{detail.name}</h1>
              {detail.is_verified && (
                <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  {t("results.verified")}
                </span>
              )}
              {detail.is_reliable && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                  {t("results.reliable")}
                </span>
              )}
              {detail.is_24h && (
                <span className="rounded-full bg-purple-50 px-2.5 py-0.5 text-xs font-semibold text-purple-800">
                  {t("results.is24h")}
                </span>
              )}
            </div>
            <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
              <MapPin className="h-4 w-4 shrink-0 text-slate-400" />
              {detail.address}
            </p>
          </div>

          <span
            className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold ${
              detail.open_now
                ? "bg-emerald-100 text-emerald-900"
                : "bg-rose-100 text-rose-900"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            {detail.open_now ? t("results.openNow") : t("results.closedNow")}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          <a
            href={`tel:${detail.phone}`}
            className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Phone className="h-4 w-4 text-brand-700" />
            {t("results.call")}
          </a>
          <a
            href={directionsUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-[46px] items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Navigation className="h-4 w-4 text-brand-700" />
            {t("results.directions")}
          </a>
          {detail.medicines.length > 0 && (
            <button
              type="button"
              onClick={() => setShowHold(true)}
              className="col-span-2 inline-flex min-h-[46px] items-center justify-center gap-2 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 sm:col-span-1"
            >
              <BookmarkCheck className="h-4 w-4" />
              {t("hold.button")}
            </button>
          )}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div>
          <h2 className="text-base font-bold text-slate-900">{t("detail.stockTitle")}</h2>
          <p className="text-xs text-slate-500">{t("detail.reportHint")}</p>
        </div>

        {reportNotice && (
          <div className="rounded-xl border border-brand-200 bg-brand-50 px-3 py-2 text-xs font-semibold text-brand-900">
            {reportNotice}
          </div>
        )}

        {detail.medicines.length === 0 ? (
          <p className="text-sm text-slate-500">{t("detail.noMedicines")}</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {detail.medicines.map((m) => (
              <li key={m.medicine_id} className="py-3 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-semibold text-slate-900">{m.brand_name}</span>{" "}
                    <span className="text-xs text-slate-600">
                      {m.strength} · {m.dosage_form}
                    </span>
                  </div>
                  <StatusBadge statusCode={m.status_code} />
                </div>
                <div className="flex flex-wrap justify-between text-xs text-slate-500">
                  <span>{m.freshness_label}</span>
                  {m.sources.length > 0 && (
                    <span>
                      {t("results.sourcesPrefix")}{" "}
                      {m.sources.map((s) => t(`sources.${s}`)).join(", ")}
                    </span>
                  )}
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleCrowdReport(m.medicine_id, true)}
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
                  >
                    <ThumbsUp className="h-3.5 w-3.5" />
                    {t("detail.foundIt")}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleCrowdReport(m.medicine_id, false)}
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-900 hover:bg-rose-100"
                  >
                    <ThumbsDown className="h-3.5 w-3.5" />
                    {t("detail.notThere")}
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <h2 className="text-base font-bold text-slate-900">{t("detail.hoursTitle")}</h2>
        <dl className="divide-y divide-slate-100 text-sm">
          {DAY_ORDER.map((day) => {
            const val = detail.opening_hours[day] ?? "09:00-23:00";
            return (
              <div key={day} className="flex justify-between py-2">
                <dt className="font-medium text-slate-700">{t(`days.${day}`)}</dt>
                <dd className="text-slate-600">
                  {val === "closed" ? t("detail.closedDay") : val}
                </dd>
              </div>
            );
          })}
        </dl>
      </section>

      {showHold && (
        <HoldModal
          pharmacyId={detail.pharmacy_id}
          pharmacyName={detail.name}
          medicineIds={detail.medicines.map((m) => m.medicine_id)}
          medicineNames={detail.medicines.map((m) => `${m.brand_name} ${m.strength}`)}
          onClose={() => setShowHold(false)}
          onCreated={(holdId) => {
            setShowHold(false);
            navigate(`/holds/${holdId}`);
          }}
        />
      )}
    </div>
  );
}
