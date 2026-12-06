import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  Navigation,
  Phone,
  XCircle,
} from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { cancelHoldRequest, getHoldRequest } from "../lib/api";
import { getOrCreateSessionId } from "../lib/session";
import type { HoldResponse } from "../lib/types";

export function HoldStatusPage() {
  const { id } = useParams<{ id: string }>();
  const { t } = useI18n();
  const [hold, setHold] = useState<HoldResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const load = useCallback(async () => {
    const holdId = Number(id);
    if (!holdId) return;
    try {
      const data = await getHoldRequest(holdId);
      setHold(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    }
  }, [id, t]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!hold || hold.status !== "pending") return;
    const timer = window.setInterval(() => {
      void load();
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hold, load]);

  const handleCancel = async () => {
    if (!hold) return;
    setCancelling(true);
    try {
      const updated = await cancelHoldRequest(hold.id, getOrCreateSessionId());
      setHold(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setCancelling(false);
    }
  };

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-center space-y-3">
        <p className="font-semibold text-rose-900">{error}</p>
        <Link to="/results" className="text-sm font-semibold text-brand-800 underline">
          {t("detail.backToResults")}
        </Link>
      </div>
    );
  }

  if (!hold) {
    return <div className="h-48 animate-pulse rounded-2xl border border-slate-200 bg-white" />;
  }

  const directionsUrl = `https://www.google.com/maps/dir/?api=1&destination=${hold.pharmacy_lat},${hold.pharmacy_lng}`;
  const isAccepted = hold.status === "accepted";
  const isPending = hold.status === "pending";

  return (
    <div className="mx-auto max-w-lg space-y-4">
      <Link
        to="/results"
        className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-800 hover:underline"
      >
        <ArrowLeft className="h-4 w-4" />
        {t("detail.backToResults")}
      </Link>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h1 className="text-xl font-bold text-slate-900">{t("hold.statusTitle")}</h1>

        <div
          className={`flex items-center gap-2.5 rounded-xl border p-3.5 text-sm font-bold ${
            isAccepted
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : isPending
                ? "border-amber-200 bg-amber-50 text-amber-900"
                : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          {isAccepted ? (
            <CheckCircle2 className="h-5 w-5 shrink-0" />
          ) : isPending ? (
            <Clock className="h-5 w-5 shrink-0" />
          ) : (
            <XCircle className="h-5 w-5 shrink-0" />
          )}
          <span>{t(`hold.statuses.${hold.status}`)}</span>
        </div>

        <p className="text-xs font-medium text-slate-600">{t("hold.honestNotice")}</p>
        {isPending && <p className="text-xs text-slate-500">{t("hold.pollingHint")}</p>}

        <div className="rounded-xl bg-slate-50 p-3.5 text-sm space-y-1">
          <div className="font-bold text-slate-900">{hold.pharmacy_name}</div>
          <div className="text-xs text-slate-600">{hold.pharmacy_address}</div>
          <div className="pt-1 text-xs text-slate-700">
            <span className="font-semibold">{t("hold.medicinesLabel")}:</span>{" "}
            {hold.medicines.map((m) => `${m.brand_name} ${m.strength}`).join(", ")}
          </div>
          <div className="text-xs text-slate-500">
            {t("hold.expiresAt")}: {new Date(hold.expires_at).toLocaleTimeString()}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <a
            href={`tel:${hold.pharmacy_phone}`}
            className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-800"
          >
            <Phone className="h-4 w-4 text-brand-700" />
            {t("results.call")}
          </a>
          <a
            href={directionsUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl bg-brand-700 px-3 py-2 text-sm font-semibold text-white"
          >
            <Navigation className="h-4 w-4" />
            {t("results.directions")}
          </a>
        </div>

        {isPending && (
          <button
            type="button"
            disabled={cancelling}
            onClick={() => void handleCancel()}
            className="min-h-[44px] w-full rounded-xl border border-rose-300 bg-white px-4 py-2 text-sm font-semibold text-rose-700 hover:bg-rose-50"
          >
            {t("hold.cancelRequest")}
          </button>
        )}
      </section>
    </div>
  );
}
