import { useEffect, useState } from "react";
import { Pill, Plus, Search } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { suggestMedicines } from "../lib/api";
import type { Medicine } from "../lib/types";

interface Props {
  onSelect: (med: Medicine) => void;
  placeholder?: string;
  selectedIds?: number[];
}

export function MedicineSearchInput({ onSelect, placeholder, selectedIds = [] }: Props) {
  const { t } = useI18n();
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<Medicine[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setSuggestions([]);
      setOpen(false);
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setLoading(true);
      try {
        const items = await suggestMedicines(trimmed);
        if (!cancelled) {
          setSuggestions(items);
          setOpen(true);
        }
      } catch {
        if (!cancelled) {
          setSuggestions([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query]);

  const handlePick = (med: Medicine) => {
    onSelect(med);
    setQuery("");
    setSuggestions([]);
    setOpen(false);
  };

  return (
    <div className="relative">
      <div className="relative flex items-center">
        <Search className="pointer-events-none absolute left-3.5 h-5 w-5 text-slate-400" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => {
            if (suggestions.length > 0) setOpen(true);
          }}
          placeholder={placeholder ?? t("home.searchPlaceholder")}
          aria-label={placeholder ?? t("home.searchPlaceholder")}
          className="w-full rounded-xl border border-slate-300 bg-white py-3.5 pl-11 pr-4 text-base text-slate-900 shadow-sm placeholder:text-slate-400 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
        />
      </div>

      {open && (
        <div className="absolute z-30 mt-1.5 w-full overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
          {loading ? (
            <div className="px-4 py-3 text-sm text-slate-500">{t("common.loading")}</div>
          ) : suggestions.length === 0 ? (
            <div className="px-4 py-3 text-sm text-slate-500">{t("results.emptyTitle")}</div>
          ) : (
            <ul className="max-h-72 divide-y divide-slate-100 overflow-y-auto">
              {suggestions.map((med) => {
                const already = selectedIds.includes(med.id);
                return (
                  <li key={med.id}>
                    <button
                      type="button"
                      onClick={() => handlePick(med)}
                      className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition hover:bg-brand-50"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <Pill className="h-4 w-4 shrink-0 text-brand-700" />
                          <span className="font-semibold text-slate-900">{med.brand_name}</span>
                          <span className="text-sm text-slate-600">
                            {med.strength} · {med.dosage_form}
                          </span>
                          {med.rx_required && (
                            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-semibold text-amber-800">
                              {t("home.rxBadge")}
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          {med.generic_name} · {med.company}
                        </p>
                      </div>
                      <span className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-brand-50 px-2.5 py-1.5 text-xs font-semibold text-brand-800">
                        <Plus className="h-3.5 w-3.5" />
                        {already ? "✓" : t("home.addMedicine")}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
