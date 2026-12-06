import React, { useState } from "react";
import { X } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { createHoldRequest } from "../lib/api";
import { getOrCreateSessionId } from "../lib/session";

interface Props {
  pharmacyId: number;
  pharmacyName: string;
  medicineIds: number[];
  medicineNames: string[];
  onClose: () => void;
  onCreated: (holdId: number) => void;
}

export function HoldModal({
  pharmacyId,
  pharmacyName,
  medicineIds,
  medicineNames,
  onClose,
  onCreated,
}: Props) {
  const { t } = useI18n();
  const [firstName, setFirstName] = useState("");
  const [phone, setPhone] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!firstName.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const hold = await createHoldRequest({
        pharmacy_id: pharmacyId,
        medicine_ids: medicineIds,
        patient_first_name: firstName.trim(),
        patient_phone: phone.trim() || undefined,
        session_id: getOrCreateSessionId(),
      });
      onCreated(hold.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="hold-modal-title"
    >
      <div className="w-full max-w-md rounded-2xl bg-white p-5 shadow-xl space-y-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 id="hold-modal-title" className="text-lg font-bold text-slate-900">
              {t("hold.modalTitle")}
            </h2>
            <p className="text-xs font-medium text-slate-600">{pharmacyName}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t("hold.cancel")}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900">
          {t("hold.honestNotice")}
        </div>

        <div className="text-xs text-slate-600">
          <span className="font-semibold">{t("hold.medicinesLabel")}:</span>{" "}
          {medicineNames.join(", ")}
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t("hold.firstName")} *
            </label>
            <input
              type="text"
              required
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t("hold.phoneOptional")}
            </label>
            <input
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+8801..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
            />
          </div>

          {error && <p className="text-xs font-semibold text-rose-700">{error}</p>}

          <div className="flex gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="min-h-[44px] flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700"
            >
              {t("hold.cancel")}
            </button>
            <button
              type="submit"
              disabled={submitting || !firstName.trim()}
              className="min-h-[44px] flex-1 rounded-xl bg-brand-700 px-4 py-2 text-sm font-bold text-white hover:bg-brand-800 disabled:bg-slate-300"
            >
              {submitting ? t("common.loading") : t("hold.submit")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
