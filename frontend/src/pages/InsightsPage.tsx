import React, { useCallback, useEffect, useState } from "react";
import { BarChart3 } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { adminGetInsights } from "../lib/api";
import type { DemandInsightsResponse } from "../lib/types";

const ADMIN_TOKEN_KEY = "ok_admin_token";

export function InsightsPage() {
  const { t, formatNum } = useI18n();
  const [token, setToken] = useState<string>(() => {
    try {
      return localStorage.getItem(ADMIN_TOKEN_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [data, setData] = useState<DemandInsightsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchInsights = useCallback(
    async (tok: string) => {
      if (!tok.trim()) return;
      setLoading(true);
      setError(null);
      try {
        const resp = await adminGetInsights(tok.trim(), 7);
        setData(resp);
        try {
          localStorage.setItem(ADMIN_TOKEN_KEY, tok.trim());
        } catch {
          // ignore
        }
      } catch (err) {
        setData(null);
        setError(err instanceof Error ? err.message : t("common.error"));
      } finally {
        setLoading(false);
      }
    },
    [t]
  );

  useEffect(() => {
    if (token) {
      void fetchInsights(token);
    }
  }, [fetchInsights, token]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void fetchInsights(token);
  };

  const maxMiss = Math.max(1, ...(data?.items.map((i) => i.unavailable_count) ?? [1]));

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
        <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
          <BarChart3 className="h-5 w-5 text-brand-700" />
          {t("insights.title")}
        </h1>
        <p className="text-xs text-slate-600 sm:text-sm">{t("insights.subtitle")}</p>
      </div>

      <form
        onSubmit={handleSubmit}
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
          className="min-h-[42px] rounded-xl bg-brand-700 px-4 py-2 text-sm font-bold text-white"
        >
          {t("admin.load")}
        </button>
      </form>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-medium text-rose-800">
          {error}
        </div>
      )}

      {data && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="text-sm font-bold text-slate-800">
            {t("insights.totalEvents", { count: data.total_events })}
          </div>

          {data.items.length === 0 ? (
            <p className="text-sm text-slate-500">{t("insights.empty")}</p>
          ) : (
            <>
              <div className="space-y-2">
                {data.items.slice(0, 8).map((row) => {
                  const pct = Math.max(8, Math.round((row.unavailable_count / maxMiss) * 100));
                  return (
                    <div key={`${row.medicine_id}-${row.area_cell}`} className="space-y-1 text-xs">
                      <div className="flex justify-between font-semibold text-slate-800">
                        <span>
                          {row.brand_name} ({row.strength}) · {row.area_cell}
                        </span>
                        <span>{formatNum(row.unavailable_count)}</span>
                      </div>
                      <div className="h-3 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-amber-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3">{t("insights.medicineCol")}</th>
                      <th className="py-2 pr-3">{t("insights.areaCol")}</th>
                      <th className="py-2 pr-3">{t("insights.unavailableCol")}</th>
                      <th className="py-2">{t("insights.totalCol")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.items.map((row) => (
                      <tr key={`${row.medicine_id}-${row.area_cell}`}>
                        <td className="py-2 pr-3 font-semibold text-slate-900">
                          {row.brand_name} ({row.generic_name} {row.strength})
                        </td>
                        <td className="py-2 pr-3 font-mono text-slate-600">{row.area_cell}</td>
                        <td className="py-2 pr-3 font-bold text-rose-700">
                          {formatNum(row.unavailable_count)}
                        </td>
                        <td className="py-2 text-slate-700">{formatNum(row.total_searches)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </div>
  );
}
