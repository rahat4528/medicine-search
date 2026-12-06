import { useEffect, useRef } from "react";
import L from "leaflet";
import { useI18n } from "../i18n/I18nContext";
import type { PharmacySearchResult } from "../lib/types";

interface Props {
  center: { lat: number; lng: number };
  results: PharmacySearchResult[];
  onSelectPharmacy?: (pharmacyId: number) => void;
}

export function PharmacyMap({ center, results, onSelectPharmacy }: Props) {
  const { t, formatNum } = useI18n();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    if (!mapRef.current) {
      mapRef.current = L.map(el, {
        center: [center.lat, center.lng],
        zoom: 14,
      });
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(mapRef.current);
    }

    const map = mapRef.current;
    map.setView([center.lat, center.lng], 14);

    // Clear existing non-tile layers
    map.eachLayer((layer) => {
      if (!(layer instanceof L.TileLayer)) {
        map.removeLayer(layer);
      }
    });

    // User location marker
    L.circleMarker([center.lat, center.lng], {
      radius: 9,
      fillColor: "#2563eb",
      color: "#ffffff",
      weight: 3,
      fillOpacity: 0.95,
    })
      .bindPopup(t("home.locationLabel"))
      .addTo(map);

    const bounds = L.latLngBounds([[center.lat, center.lng]]);

    results.forEach((p) => {
      const color = p.covers_all
        ? "#059669"
        : p.coverage_count > 0
          ? "#d97706"
          : "#64748b";
      const marker = L.circleMarker([p.lat, p.lng], {
        radius: 10,
        fillColor: color,
        color: "#ffffff",
        weight: 2.5,
        fillOpacity: 0.95,
      }).addTo(map);

      const distText =
        p.distance_m < 1000
          ? t("results.distanceMeters", { m: Math.round(p.distance_m) })
          : t("results.distanceKm", { km: formatNum((p.distance_m / 1000).toFixed(1)) });

      const covText = t("results.coverage", {
        covered: p.coverage_count,
        total: p.total_requested,
      });

      const popupEl = document.createElement("div");
      popupEl.className = "text-sm space-y-1";
      popupEl.innerHTML = `
        <div class="font-bold text-slate-900">${p.name}</div>
        <div class="text-xs text-slate-600">${distText} · ${covText}</div>
        <div class="text-xs ${p.open_now ? "text-emerald-700" : "text-rose-700"} font-semibold">
          ${p.open_now ? t("results.openNow") : t("results.closedNow")}
        </div>
      `;
      if (onSelectPharmacy) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className =
          "mt-1 rounded bg-emerald-700 px-2.5 py-1 text-xs font-semibold text-white";
        btn.textContent = t("results.details");
        btn.onclick = () => onSelectPharmacy(p.pharmacy_id);
        popupEl.appendChild(btn);
      }

      marker.bindPopup(popupEl);
      bounds.extend([p.lat, p.lng]);
    });

    if (results.length > 0) {
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: 15 });
    }
  }, [center.lat, center.lng, results, t, formatNum, onSelectPharmacy]);

  useEffect(() => {
    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className="h-[420px] w-full rounded-2xl border border-slate-200 bg-slate-100 shadow-sm"
      aria-label={t("results.mapTab")}
    />
  );
}
