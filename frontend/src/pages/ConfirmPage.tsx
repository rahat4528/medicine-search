import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, ArrowLeft, RefreshCw, Search, Trash2 } from "lucide-react";
import { MedicineSearchInput } from "../components/MedicineSearchInput";
import { useI18n } from "../i18n/I18nContext";
import { useSearchState } from "../lib/SearchContext";

export function ConfirmPage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const { medicines, addMedicine, removeMedicine, replaceMedicine, scanCandidates } =
    useSearchState();
  const [replacingId, setReplacingId] = useState<number | null>(null);

  const scanInfoByMedId = new Map(
    scanCandidates
      .filter((c) => c.matched_medicine !== null)
      .map((c) => [c.matched_medicine!.id, c])
  );

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">{t("confirm.title")}</h1>
          <p className="mt-1 text-sm text-slate-600">{t("confirm.subtitle")}</p>
        </div>
        <button
          type="button"
          onClick={() => navigate("/")}
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-4 w-4" />
          {t("confirm.backHome")}
        </button>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900 sm:text-sm">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
        <p>{t("confirm.ocrHonesty")}</p>
      </div>

      {medicines.some((m) => m.rx_required) && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-900">
          {t("home.rxWarning")}
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        {medicines.length === 0 ? (
          <p className="py-4 text-center text-sm text-slate-500">{t("confirm.empty")}</p>
        ) : (
          <ul className="space-y-3">
            {medicines.map((med) => (
              <li
                key={med.id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 space-y-2"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-bold text-slate-900">{med.brand_name}</span>
                      <span className="text-sm text-slate-600">
                        {med.strength} · {med.dosage_form}
                      </span>
                      {med.rx_required && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs font-semibold text-amber-800">
                          {t("home.rxBadge")}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500">
                      {med.generic_name} · {med.company}
                    </p>
                    {scanInfoByMedId.has(med.id) && (
                      <p className="mt-0.5 text-[11px] text-brand-800">
                        OCR: &ldquo;{scanInfoByMedId.get(med.id)!.raw_text}&rdquo; (
                        {Math.round(scanInfoByMedId.get(med.id)!.match_score)}%)
                      </p>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setReplacingId(replacingId === med.id ? null : med.id)
                      }
                      className="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      {replacingId === med.id ? t("confirm.cancelReplace") : t("confirm.replace")}
                    </button>
                    <button
                      type="button"
                      onClick={() => removeMedicine(med.id)}
                      className="inline-flex min-h-[40px] items-center gap-1 rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      {t("confirm.remove")}
                    </button>
                  </div>
                </div>

                {replacingId === med.id && (
                  <div className="pt-2">
                    <MedicineSearchInput
                      onSelect={(nextMed) => {
                        replaceMedicine(med.id, nextMed);
                        setReplacingId(null);
                      }}
                    />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}

        <div className="border-t border-slate-100 pt-4">
          <div className="mb-2 text-sm font-semibold text-slate-800">{t("confirm.addMore")}</div>
          <MedicineSearchInput
            onSelect={addMedicine}
            selectedIds={medicines.map((m) => m.id)}
          />
        </div>

        <button
          type="button"
          disabled={medicines.length === 0}
          onClick={() => navigate("/results")}
          className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-brand-700 px-5 py-3 text-base font-bold text-white shadow-sm transition hover:bg-brand-800 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          <Search className="h-5 w-5" />
          <span>{t("confirm.searchBtn")}</span>
        </button>
      </section>
    </div>
  );
}
