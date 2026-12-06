import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import bnDict from "./bn.json";
import enDict from "./en.json";

export type Language = "bn" | "en";

const DICTIONARIES: Record<Language, Record<string, unknown>> = {
  bn: bnDict,
  en: enDict,
};

const BANGLA_DIGITS = ["০", "১", "২", "৩", "৪", "৫", "৬", "৭", "৮", "৯"];

export function toBanglaDigits(value: string | number): string {
  return String(value).replace(/\d/g, (d) => BANGLA_DIGITS[Number(d)] ?? d);
}

export function detectDefaultLanguage(): Language {
  try {
    const saved = localStorage.getItem("ok_lang");
    if (saved === "en" || saved === "bn") {
      return saved;
    }
    const browserLang = (navigator.language || "").toLowerCase();
    if (browserLang.startsWith("en")) {
      return "en";
    }
    // Fall back to Bangla as required by Product Rules
    return "bn";
  } catch {
    return "bn";
  }
}

function resolveKey(dict: Record<string, unknown>, key: string): string | null {
  const parts = key.split(".");
  let current: unknown = dict;
  for (const part of parts) {
    if (current && typeof current === "object" && part in current) {
      current = (current as Record<string, unknown>)[part];
    } else {
      return null;
    }
  }
  return typeof current === "string" ? current : null;
}

interface I18nContextValue {
  lang: Language;
  setLang: (lang: Language) => void;
  toggleLang: () => void;
  bnNumerals: boolean;
  setBnNumerals: (val: boolean) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
  formatNum: (val: string | number) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({
  children,
  initialLang,
}: {
  children: React.ReactNode;
  initialLang?: Language;
}) {
  const [lang, setLangState] = useState<Language>(() => initialLang ?? detectDefaultLanguage());
  const [bnNumerals, setBnNumeralsState] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem("ok_bn_numerals");
      if (saved !== null) return saved === "true";
      return (initialLang ?? detectDefaultLanguage()) === "bn";
    } catch {
      return false;
    }
  });

  const setLang = (next: Language) => {
    setLangState(next);
    try {
      localStorage.setItem("ok_lang", next);
    } catch {
      // ignore storage errors
    }
  };

  const setBnNumerals = (val: boolean) => {
    setBnNumeralsState(val);
    try {
      localStorage.setItem("ok_bn_numerals", String(val));
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const value = useMemo<I18nContextValue>(() => {
    const formatNum = (val: string | number) => {
      return lang === "bn" && bnNumerals ? toBanglaDigits(val) : String(val);
    };

    const t = (key: string, params?: Record<string, string | number>): string => {
      const template =
        resolveKey(DICTIONARIES[lang], key) ??
        resolveKey(DICTIONARIES.en, key) ??
        key;
      if (!params) return template;
      return template.replace(/\{(\w+)\}/g, (_, k) => {
        const raw = params[k];
        if (raw === undefined) return `{${k}}`;
        return typeof raw === "number" ? formatNum(raw) : String(raw);
      });
    };

    return {
      lang,
      setLang,
      toggleLang: () => setLang(lang === "en" ? "bn" : "en"),
      bnNumerals,
      setBnNumerals,
      t,
      formatNum,
    };
  }, [lang, bnNumerals]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error("useI18n must be used within I18nProvider");
  }
  return ctx;
}
