import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, MessageSquare, RefreshCw, Send, XCircle } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import {
  getSimInbox,
  listSimPharmacies,
  simAnswerPing,
  simRespondHold,
} from "../lib/api";
import type { SimInbox, SimPharmacySummary } from "../lib/types";

export function SimulatorPage() {
  const { t } = useI18n();
  const [pharmacies, setPharmacies] = useState<SimPharmacySummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [inbox, setInbox] = useState<SimInbox | null>(null);
  const [loading, setLoading] = useState(false);
  const [pingChoices, setPingChoices] = useState<Record<string, boolean>>({});

  const loadPharmacies = useCallback(async () => {
    const list = await listSimPharmacies();
    setPharmacies(list);
    setSelectedId((prev) => {
      if (prev) return prev;
      const withWork = list.find((p) => p.pending_holds_count > 0 || p.pending_pings_count > 0);
      return (withWork ?? list[0])?.id ?? null;
    });
  }, []);

  const loadInbox = useCallback(async (pid: number) => {
    setLoading(true);
    try {
      const data = await getSimInbox(pid);
      setInbox(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPharmacies();
  }, [loadPharmacies]);

  useEffect(() => {
    if (selectedId) {
      void loadInbox(selectedId);
      const timer = window.setInterval(() => {
        void loadInbox(selectedId);
      }, 4000);
      return () => window.clearInterval(timer);
    }
  }, [selectedId, loadInbox]);

  const handleHoldDecision = async (holdId: number, decision: "accept" | "decline") => {
    await simRespondHold(holdId, decision);
    if (selectedId) {
      await loadInbox(selectedId);
      await loadPharmacies();
    }
  };

  const getPingChoice = (pingId: number, medId: number): boolean => {
    const key = `${pingId}:${medId}`;
    return pingChoices[key] ?? true;
  };

  const setPingChoice = (pingId: number, medId: number, available: boolean) => {
    setPingChoices((prev) => ({ ...prev, [`${pingId}:${medId}`]: available }));
  };

  const handleAnswerPing = async (pingId: number, medIds: number[]) => {
    await simAnswerPing(
      pingId,
      medIds.map((mid) => ({
        medicine_id: mid,
        available: getPingChoice(pingId, mid),
      }))
    );
    if (selectedId) {
      await loadInbox(selectedId);
      await loadPharmacies();
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-sky-200 bg-sky-50 p-5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <MessageSquare className="h-5 w-5 text-sky-700" />
            {t("sim.title")}
          </h1>
          <button
            type="button"
            onClick={() => {
              void loadPharmacies();
              if (selectedId) void loadInbox(selectedId);
            }}
            className="inline-flex min-h-[38px] items-center gap-1 rounded-lg border border-sky-300 bg-white px-3 py-1.5 text-xs font-semibold text-sky-900"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {t("sim.refresh")}
          </button>
        </div>
        <p className="text-xs text-slate-700 sm:text-sm">{t("sim.subtitle")}</p>

        <div className="pt-2">
          <label className="mb-1 block text-xs font-semibold text-slate-800">
            {t("sim.selectPharmacy")}
          </label>
          <select
            value={selectedId ?? ""}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm font-medium"
          >
            {pharmacies.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.pending_holds_count} holds, {p.pending_pings_count} pings)
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && !inbox && (
        <div className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white" />
      )}

      {inbox && (
        <div className="grid gap-5 md:grid-cols-2">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-base font-bold text-slate-900">{t("sim.pendingHolds")}</h2>
            {inbox.pending_holds.length === 0 ? (
              <p className="text-xs text-slate-500">{t("sim.noPendingHolds")}</p>
            ) : (
              <ul className="space-y-3">
                {inbox.pending_holds.map((h) => (
                  <li
                    key={h.id}
                    className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 space-y-2.5"
                  >
                    <div className="text-sm font-bold text-slate-900">
                      {t("sim.patient")}: {h.patient_first_name}
                    </div>
                    <div className="text-xs text-slate-700">{h.medicine_names.join(", ")}</div>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => void handleHoldDecision(h.id, "accept")}
                        className="inline-flex min-h-[42px] items-center justify-center gap-1 rounded-xl bg-emerald-700 px-3 py-2 text-xs font-bold text-white hover:bg-emerald-800"
                      >
                        <CheckCircle2 className="h-4 w-4" />
                        {t("sim.accept")}
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleHoldDecision(h.id, "decline")}
                        className="inline-flex min-h-[42px] items-center justify-center gap-1 rounded-xl border border-rose-300 bg-white px-3 py-2 text-xs font-bold text-rose-700 hover:bg-rose-50"
                      >
                        <XCircle className="h-4 w-4" />
                        {t("sim.decline")}
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {inbox.recent_holds.length > 0 && (
              <div className="border-t border-slate-100 pt-3 space-y-1.5">
                <h3 className="text-xs font-bold text-slate-500">{t("sim.recentHolds")}</h3>
                {inbox.recent_holds.map((h) => (
                  <div key={h.id} className="flex justify-between text-xs text-slate-600">
                    <span>
                      {h.patient_first_name} — {h.medicine_names.join(", ")}
                    </span>
                    <span className="font-semibold uppercase">{h.status}</span>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-base font-bold text-slate-900">{t("sim.pendingPings")}</h2>
            {inbox.pending_pings.length === 0 ? (
              <p className="text-xs text-slate-500">{t("sim.noPendingPings")}</p>
            ) : (
              <ul className="space-y-3">
                {inbox.pending_pings.map((p) => (
                  <li
                    key={p.id}
                    className="rounded-xl border border-sky-200 bg-sky-50/60 p-3.5 space-y-2.5"
                  >
                    <ul className="space-y-2">
                      {p.medicine_ids.map((mid, idx) => {
                        const available = getPingChoice(p.id, mid);
                        return (
                          <li key={mid} className="flex items-center justify-between gap-2 text-xs">
                            <span className="font-semibold text-slate-900">
                              {p.medicine_names[idx] ?? `#${mid}`}
                            </span>
                            <div className="flex gap-1.5">
                              <button
                                type="button"
                                onClick={() => setPingChoice(p.id, mid, true)}
                                className={`rounded-lg border px-2.5 py-1 font-bold ${
                                  available
                                    ? "border-emerald-700 bg-emerald-700 text-white"
                                    : "border-slate-300 bg-white text-slate-700"
                                }`}
                              >
                                {t("sim.yes")}
                              </button>
                              <button
                                type="button"
                                onClick={() => setPingChoice(p.id, mid, false)}
                                className={`rounded-lg border px-2.5 py-1 font-bold ${
                                  !available
                                    ? "border-rose-700 bg-rose-700 text-white"
                                    : "border-slate-300 bg-white text-slate-700"
                                }`}
                              >
                                {t("sim.no")}
                              </button>
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                    <button
                      type="button"
                      onClick={() => void handleAnswerPing(p.id, p.medicine_ids)}
                      className="inline-flex min-h-[42px] w-full items-center justify-center gap-1.5 rounded-xl bg-sky-700 px-3 py-2 text-xs font-bold text-white hover:bg-sky-800"
                    >
                      <Send className="h-3.5 w-3.5" />
                      {t("sim.submitPing")}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
