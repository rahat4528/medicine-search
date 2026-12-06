import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { Building2, CheckCircle2, MapPin } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { DEFAULT_CENTER, joinPharmacy } from "../lib/api";

export function JoinPharmacyPage() {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");
  const [licenseNumber, setLicenseNumber] = useState("");
  const [is24h, setIs24h] = useState(false);
  const [lat, setLat] = useState(DEFAULT_CENTER.lat);
  const [lng, setLng] = useState(DEFAULT_CENTER.lng);
  const [submitting, setSubmitting] = useState(false);
  const [submittedMsg, setSubmittedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.CircleMarker | null>(null);

  useEffect(() => {
    const el = mapContainerRef.current;
    if (!el || mapRef.current) return;

    const map = L.map(el, { center: [lat, lng], zoom: 14 });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);

    const marker = L.circleMarker([lat, lng], {
      radius: 10,
      fillColor: "#047857",
      color: "#ffffff",
      weight: 3,
      fillOpacity: 0.95,
    }).addTo(map);

    map.on("click", (ev: L.LeafletMouseEvent) => {
      const nextLat = Number(ev.latlng.lat.toFixed(5));
      const nextLng = Number(ev.latlng.lng.toFixed(5));
      setLat(nextLat);
      setLng(nextLng);
      marker.setLatLng([nextLat, nextLng]);
    });

    mapRef.current = map;
    markerRef.current = marker;

    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
  }, []); // mount map once

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setSubmittedMsg(null);
    try {
      const res = await joinPharmacy({
        name,
        address,
        phone,
        lat,
        lng,
        license_number: licenseNumber || undefined,
        is_24h: is24h,
      });
      setSubmittedMsg(`${t("join.submitted")} (#${res.pharmacy_id})`);
      setName("");
      setAddress("");
      setPhone("");
      setLicenseNumber("");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.error"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex items-center gap-2.5">
          <Building2 className="h-6 w-6 text-brand-700" />
          <div>
            <h1 className="text-xl font-bold text-slate-900">{t("join.title")}</h1>
            <p className="text-xs text-slate-600">{t("join.subtitle")}</p>
          </div>
        </div>

        {submittedMsg && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-semibold text-emerald-900">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            <span>{submittedMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t("join.name")} *
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t("join.address")} *
            </label>
            <input
              type="text"
              required
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                {t("join.phone")} *
              </label>
              <input
                type="tel"
                required
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                {t("join.license")}
              </label>
              <input
                type="text"
                value={licenseNumber}
                onChange={(e) => setLicenseNumber(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-sm font-medium text-slate-800">
            <input
              type="checkbox"
              checked={is24h}
              onChange={(e) => setIs24h(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-brand-700"
            />
            {t("join.is24h")}
          </label>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span className="inline-flex items-center gap-1 font-semibold">
                <MapPin className="h-3.5 w-3.5 text-brand-700" />
                {t("join.pinHint")}
              </span>
              <span>
                {lat}, {lng}
              </span>
            </div>
            <div
              ref={mapContainerRef}
              className="h-56 w-full rounded-xl border border-slate-200 bg-slate-100"
            />
          </div>

          {error && <p className="text-xs font-semibold text-rose-700">{error}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="min-h-[48px] w-full rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-brand-800 disabled:bg-slate-300"
          >
            {submitting ? t("common.loading") : t("join.submit")}
          </button>
        </form>
      </div>
    </div>
  );
}
