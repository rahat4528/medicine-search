import React, { createContext, useCallback, useContext, useState } from "react";
import { DEFAULT_CENTER, DEFAULT_RADIUS_M } from "./api";
import type { Medicine, ScanCandidate, SearchFilters, SearchResponse } from "./types";

interface SearchContextValue {
  medicines: Medicine[];
  setMedicines: React.Dispatch<React.SetStateAction<Medicine[]>>;
  addMedicine: (med: Medicine) => void;
  removeMedicine: (id: number) => void;
  replaceMedicine: (oldId: number, nextMed: Medicine) => void;
  clearMedicines: () => void;
  scanCandidates: ScanCandidate[];
  setScanCandidates: React.Dispatch<React.SetStateAction<ScanCandidate[]>>;
  filters: SearchFilters;
  setFilters: React.Dispatch<React.SetStateAction<SearchFilters>>;
  lastSearch: SearchResponse | null;
  setLastSearch: (resp: SearchResponse | null) => void;
}

const SearchContext = createContext<SearchContextValue | null>(null);

const LAST_SEARCH_CACHE_KEY = "ok_last_search_cache";

export function SearchStateProvider({ children }: { children: React.ReactNode }) {
  const [medicines, setMedicines] = useState<Medicine[]>([]);
  const [scanCandidates, setScanCandidates] = useState<ScanCandidate[]>([]);
  const [filters, setFilters] = useState<SearchFilters>({
    lat: DEFAULT_CENTER.lat,
    lng: DEFAULT_CENTER.lng,
    radius_m: DEFAULT_RADIUS_M,
    include_alternatives: true,
    open_now_only: false,
    only_24h: false,
    usingGps: false,
  });
  const [lastSearch, setLastSearchState] = useState<SearchResponse | null>(() => {
    try {
      const raw = localStorage.getItem(LAST_SEARCH_CACHE_KEY);
      return raw ? (JSON.parse(raw) as SearchResponse) : null;
    } catch {
      return null;
    }
  });

  const addMedicine = useCallback((med: Medicine) => {
    setMedicines((prev) => (prev.some((m) => m.id === med.id) ? prev : [...prev, med]));
  }, []);

  const removeMedicine = useCallback((id: number) => {
    setMedicines((prev) => prev.filter((m) => m.id !== id));
  }, []);

  const replaceMedicine = useCallback((oldId: number, nextMed: Medicine) => {
    setMedicines((prev) => {
      const withoutDup = prev.filter((m) => m.id !== nextMed.id || m.id === oldId);
      return withoutDup.map((m) => (m.id === oldId ? nextMed : m));
    });
  }, []);

  const clearMedicines = useCallback(() => {
    setMedicines([]);
    setScanCandidates([]);
  }, []);

  const setLastSearch = useCallback((resp: SearchResponse | null) => {
    setLastSearchState(resp);
    try {
      if (resp) {
        localStorage.setItem(LAST_SEARCH_CACHE_KEY, JSON.stringify(resp));
      } else {
        localStorage.removeItem(LAST_SEARCH_CACHE_KEY);
      }
    } catch {
      // ignore quota errors
    }
  }, []);

  return (
    <SearchContext.Provider
      value={{
        medicines,
        setMedicines,
        addMedicine,
        removeMedicine,
        replaceMedicine,
        clearMedicines,
        scanCandidates,
        setScanCandidates,
        filters,
        setFilters,
        lastSearch,
        setLastSearch,
      }}
    >
      {children}
    </SearchContext.Provider>
  );
}

export function useSearchState(): SearchContextValue {
  const ctx = useContext(SearchContext);
  if (!ctx) {
    throw new Error("useSearchState must be used within SearchStateProvider");
  }
  return ctx;
}
