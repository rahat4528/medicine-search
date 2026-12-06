import React, { useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, CheckCircle2, ShieldAlert, XCircle } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import {
  adminApprovePharmacy,
  adminListPharmacies,
  adminRejectPharmacy,
} from "../lib/api";
import type { AdminApproveResponse, AdminPharmacy } from "../lib/types";

const ADMIN_TOKEN_KEY = "ok_admin_token";

export function AdminPage() {
  const { t } = useI18n();
  const [token, setToken] = useState<string>(() => {
    try {
      return localStorage.getItem(ADMIN_TOKEN_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [pharmacies, setPharmacies] = useState<AdminPharmacy[] | null>(null);
  const [approvedInfo, setApprovedInfo] = useState<AdminApproveResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadQueue = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!token.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const list = await adminListPharmacies(token.trim(), "pending");
      setPharmacies(list);
      try {
        localStorage.setItem(ADMIN_TOKEN_KEY, token.trim());
      } catch {
        // ignore
      }
    } catch (err) {
      setPharmacies(null);
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setLoading(false);
    }
  };

  const handleApprove = async (id: number) => {
    const res = await adminApprovePharmacy(token.trim(), id);
    setApprovedInfo(res);
    await loadQueue();
  };

  const handleReject = async (id: number) => {
    await adminRejectPharmacy(token.trim(), id);
    await loadQueue();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-5 w-5 text-brand-700" />
          <h1 className="text-xl font-bold text-slate-900">{t("admin.title")}</h1>
        </div>
        <Link
          to="/admin/insights"
          className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 px-3.5 py-2 text-xs font-bold text-brand-800 hover:bg-brand-100"
        >
          <BarChart3 className="h-4 w-4" />
          {t("admin.insightsNav")}
        </Link>
      </div>

      <form
        onSubmit={loadQueue}
        className="flex flex-wrap items-end gap-2 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="flex-1 min-w-[220px]">
          <label className="mb-1 block text-xs font-semibold text-slate-700">
            {t("admin.tokenLabel")}
          </label>
          <input
            type="password"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={loading || !token.trim()}
          className="min-h-[42px] rounded-xl bg-brand-700 px-4 py-2 text-sm font-bold text-white hover:bg-brand-800 disabled:bg-slate-300"
        >
          {loading ? t("common.loading") : t("admin.load")}
        </button>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-medium text-rose-800">
          {error}
        </div>
      )}

      {approvedInfo && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-950 space-y-1">
          <div className="font-bold">{t("admin.approvedLink")}</div>
          <div className="break-all rounded bg-white px-3 py-2 font-mono text-xs">
            <Link to={approvedInfo.dashboard_url} className="text-brand-800 underline">
              {approvedInfo.dashboard_url}
            </Link>
          </div>
        </div>
      )}

      {pharmacies && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          {pharmacies.length === 0 ? (
            <p className="text-sm text-slate-500">{t("admin.noPending")}</p>
          ) : (
            <ul className="space-y-3">
              {pharmacies.map((p) => (
                <li
                  key={p.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="font-bold text-slate-900">{p.name}</div>
                      <div className="text-xs text-slate-600">
                        {p.address} · {p.phone}
                      </div>
                      {p.license_number && (
                        <div className="text-xs text-slate-500">License: {p.license_number}</div>
                      )}
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleApprove(p.id)}
                        className="inline-flex min-h-[40px] items-center gap-1 rounded-xl bg-emerald-700 px-3 py-1.5 text-xs font-bold text-white"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        {t("admin.approve")}
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleReject(p.id)}
                        className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-rose-300 bg-white px-3 py-1.5 text-xs font-bold text-rose-700"
                      >
                        <XCircle className="h-4 w-4" />
                        {t("admin.reject")}
                      </button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
