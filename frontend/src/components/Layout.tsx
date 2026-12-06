import React, { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Cross, Globe, PhoneCall, WifiOff } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";

export function Layout({ children }: { children: React.ReactNode }) {
  const { lang, setLang, bnNumerals, setBnNumerals, t } = useI18n();
  const location = useLocation();
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== "undefined" ? !navigator.onLine : false
  );

  useEffect(() => {
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  const navLinks = [
    { to: "/", label: t("nav.home") },
    { to: "/confirm", label: t("nav.confirm") },
    { to: "/results", label: t("nav.results") },
    { to: "/dashboard", label: t("nav.dashboard") },
    { to: "/sim", label: t("nav.simulator") },
    { to: "/join", label: t("nav.join") },
    { to: "/privacy", label: t("nav.privacy") },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="flex items-center gap-2.5 min-w-0">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-700 text-white shadow-sm">
              <Cross className="h-5 w-5" />
            </span>
            <div className="min-w-0">
              <div className="truncate text-base font-bold leading-tight text-brand-900">
                {t("app.name")}
              </div>
              <div className="truncate text-xs text-slate-500">{t("app.subtitle")}</div>
            </div>
          </Link>

          <div className="flex items-center gap-2">
            {lang === "bn" && (
              <button
                type="button"
                onClick={() => setBnNumerals(!bnNumerals)}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                  bnNumerals
                    ? "border-brand-600 bg-brand-50 text-brand-800"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {t("app.banglaNumerals")}
              </button>
            )}

            <div
              className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-0.5"
              role="group"
              aria-label="Language switch"
            >
              <button
                type="button"
                onClick={() => setLang("bn")}
                className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                  lang === "bn"
                    ? "bg-white text-brand-800 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <Globe className="h-3.5 w-3.5" />
                বাংলা
              </button>
              <button
                type="button"
                onClick={() => setLang("en")}
                className={`rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                  lang === "en"
                    ? "bg-white text-brand-800 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                EN
              </button>
            </div>
          </div>
        </div>

        <nav className="mx-auto flex max-w-4xl gap-1 overflow-x-auto px-4 pb-2">
          {navLinks.map((item) => {
            const active = location.pathname === item.to;
            return (
              <Link
                key={item.to}
                to={item.to}
                className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  active
                    ? "bg-brand-700 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        {isOffline && (
          <div className="border-t border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs font-medium text-amber-900">
            <span className="inline-flex items-center gap-1.5">
              <WifiOff className="h-3.5 w-3.5" />
              {t("app.offlineBanner")}
            </span>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-5">{children}</main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-4xl space-y-2 px-4 py-4 text-xs text-slate-600">
          <p className="font-medium text-slate-700">{t("app.availabilityNotice")}</p>
          <p>{t("app.availabilityOnly")}</p>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <p className="inline-flex items-center gap-1.5 font-semibold text-rose-700">
              <PhoneCall className="h-3.5 w-3.5 shrink-0" />
              {t("app.emergencyNotice")}
            </p>
            <div className="flex items-center gap-3 text-slate-500">
              <Link to="/admin" className="hover:text-brand-800 hover:underline">
                {t("admin.title")}
              </Link>
              <Link to="/admin/insights" className="hover:text-brand-800 hover:underline">
                {t("admin.insightsNav")}
              </Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
