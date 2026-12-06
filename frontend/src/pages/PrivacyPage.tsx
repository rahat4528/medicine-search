import { ShieldCheck, ShieldOff } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import bnDict from "../i18n/bn.json";
import enDict from "../i18n/en.json";

export function PrivacyPage() {
  const { lang, t } = useI18n();
  const dict = lang === "bn" ? bnDict : enDict;

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2">
        <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">{t("privacy.title")}</h1>
        <p className="text-sm text-slate-600">{t("privacy.subtitle")}</p>
      </div>

      <section className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-5 space-y-3">
        <h2 className="flex items-center gap-2 text-base font-bold text-emerald-950">
          <ShieldCheck className="h-5 w-5 text-emerald-700" />
          {t("privacy.storedTitle")}
        </h2>
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-800">
          {dict.privacy.storedItems.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border border-rose-200 bg-rose-50/50 p-5 space-y-3">
        <h2 className="flex items-center gap-2 text-base font-bold text-rose-950">
          <ShieldOff className="h-5 w-5 text-rose-700" />
          {t("privacy.notStoredTitle")}
        </h2>
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-800">
          {dict.privacy.notStoredItems.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
