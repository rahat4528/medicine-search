# Progress Log — Medicine Search (Oushudh Khoj / ওষুধ খোঁজ)

## Step A1 — Project Setup
- **Done:** Created repo structure (`backend/`, `frontend/`, `scripts/`), `docker-compose.yml` (PostGIS + backend + frontend), `Makefile`, `.env.example`, structured JSON logging, CORS, `slowapi` rate-limit wiring, and `GET /api/health`.
- **Tested:** Verified `docker compose config --quiet`, `pytest` (`test_health.py`), `ruff check .`, frontend Vite production build, and live Uvicorn `/api/health`.
- **Next:** Step A2 — align database schema with `pharmacies.lat/lng`, `license_number`, `dashboard_token_hash`, `status`, and anonymous `search_events`.

## Step A2 — Database Schema (Alembic)
- **Done:** Aligned `pharmacies` (`lat`, `lng`, optional PostGIS `location`, `license_number`, `dashboard_token_hash`, `status`), added `search_events`, `slowapi` limiter, and Alembic migration `0002_phase_a_schema`.
- **Tested:** Verified Alembic `--sql` PostgreSQL/PostGIS/pg_trgm DDL, SQLite upgrade/downgrade cycle, and CRUD/relationship tests (`4 passed`).
- **Next:** Step A3 — create sample Bangladesh medicines & Dhaka pharmacies CSVs, idempotent seed & demo-reset, medicine importer, and sample prescription generator.

## Step A3 — Seed Data and Demo Reliability
- **Done:** Created `seed/medicines.csv` (84 sample BD medicines), `seed/pharmacies.csv` (20 Dhaka pharmacies), idempotent `seed_data.py` with `--demo-reset` scripted 3-medicine scenario, `import_medicines.py`, and `make_sample_prescription.py`.
- **Tested:** Generated `sample_prescription.png`, passed `test_seed.py` (idempotency, demo-reset cleanup, custom CSV import) and `ruff check .` (`7 passed`).
- **Next:** Step A4 — implement medicine autocomplete, normalization (`normalize`), and same-generic/strength/form `alternatives`.

## Step A4 — Medicine Search and Normalization
- **Done:** Implemented `GET /api/medicines/suggest?q=`, `POST /api/medicines/normalize`, `GET /api/medicines/{id}/alternatives`, Bangla transliteration, strength/form token parsing, and exact generic+strength+form matching.
- **Tested:** Passed `test_medicines.py` (prefix, generic, Bangla, typo+0.5g+form normalization, exact alternatives, top-10 cap) and `ruff check .` (`11 passed`).
- **Next:** Step A5 — build the Stock Confidence Engine with time decay, source weights, human freshness labels, and crowd anti-abuse.

## Step A5 — Stock Confidence Engine
- **Done:** Implemented 48h time-decayed weighted confidence scoring (`owner_dashboard` 1.0, `ping_reply` 0.9, `csv_upload` 0.85, `crowd` 0.5; half-life 6h), human freshness labels, crowd-only 0.55 cap, and 10-minute session anti-abuse check.
- **Tested:** Passed 7 fixed-timestamp unit tests covering `Likely in stock`, `Likely out`, `Unconfirmed`, `No data`, 48h cutoff, time decay, crowd cap, and 10-min rate limit (`18 passed` total).
- **Next:** Step A6 — implement geo search (`postgis` + `haversine` DistanceBackend), opening hours check (`Asia/Dhaka`), ranking, 2-pharmacy best split, and anonymous `search_events`.

## Step A6 — Search and Ranking API
- **Done:** Built `DistanceBackend` (`postgis` + `haversine` fallback), `POST /api/search` (Asia/Dhaka `open_now`, `open_now_only`, `only_24h`, alternatives, 5-tier ranking, 2-pharmacy `best_split`, hard cap 30, anonymous `search_events`), and `GET /api/pharmacies/{id}`.
- **Tested:** Passed 6 search/ranking/split/timezone/backend tests including the scripted 3-medicine demo scenario (`24 passed` total).
- **Next:** Step A7 — build the mobile-first patient PWA (typed flow: Home, Confirm list, Results list + Leaflet map, Pharmacy detail) with EN/BN i18n, then tag `v0.1-mvp`.

## Step A7 — Patient Frontend (Typed Flow) & MVP Tag
- **Done:** Built mobile-first React + TypeScript + Tailwind PWA pages (`HomePage`, `ConfirmPage`, `ResultsPage` with List + Leaflet/OSM Map tabs, `PharmacyDetailPage`), EN/BN JSON i18n with browser-language fallback to Bangla and Bangla numerals toggle, `StatusBadge` (icons + text), and fixed `SearchContext` callback stability.
- **Tested:** Passed `tsc --noEmit`, `vitest --run` (`TypedFlow.test.tsx`), `vite build`, `pytest` (`24 passed`), and `ruff check .`.
- **Next:** Phase B Step B1 — implement Pharmacy Dashboard (magic-link auth, 1-tap stock toggles, opening-hours editor, and bulk CSV upload preview/apply).

## Step B1 — Pharmacy Dashboard and CSV Upload
- **Done:** Implemented magic-link SHA-256 + `hmac.compare_digest` auth (`GET /api/pharmacy/me`), 1-tap `POST /api/pharmacy/stock`, `PUT /api/pharmacy/hours`, `POST /api/pharmacy/stock/bulk-csv` (preview + apply, max 5,000 rows), source-level confidence refresh, and `/dashboard` UI.
- **Tested:** Passed `test_pharmacy_dashboard.py` (auth failures, immediate search refresh on toggle, hours, CSV preview/apply, >5,000 row limit), `tsc`, `vitest`, `vite build`, and `ruff check .` (`27` backend + `1` frontend tests passed).
- **Next:** Step B2 — implement Hold Request state machine, 24h phone cleanup/expiry background task, and `/sim` Pharmacy Simulator.

## Step B2 — Hold Flow and Pharmacy Simulator
- **Done:** Built Hold Request state machine (`POST /api/holds`, `GET /api/holds/{id}`, `POST /api/holds/{id}/cancel`, `/api/pharmacy/holds/{id}/respond`), 30-min expiry + 24h `patient_phone` purge background loop, `/api/sim/*` endpoints, `HoldModal`, `HoldStatusPage` (3s live polling), and `/sim` Pharmacy Simulator.
- **Tested:** Passed `test_holds.py` (create -> accept in `/sim` -> poll, cancel auth/conflict, expiry + 24h phone cleanup), `vitest`, `tsc`, `vite build`, and `ruff check .` (`30` backend + `1` frontend tests passed).
- **Next:** Step B3 — implement "Verify now" live ping (3 top stale/unconfirmed pharmacies, 15-min cooldown), `/sim` + dashboard + optional Telegram bot webhook replies, and live results re-ranking.

## Step B3 — "Verify Now" Live Ping & Telegram Bot
- **Done:** Built `POST /api/pings/verify` (max 3 pharmacies, 15-min cooldown), `GET /api/pings/status`, `POST /api/sim/pings/{id}/answer`, `POST /api/pharmacy/pings/{id}/answer`, optional Telegram bot webhook (`POST /api/bot/webhook` with `/start` deep-link + inline callbacks), and live 3s polling + auto re-rank in `ResultsPage` + Yes/No UI in `/sim` and `/dashboard`.
- **Tested:** Passed `test_pings_and_bot.py` (cooldown, `/sim` reply -> search rank update, Telegram webhook linking + callback), `vitest`, `tsc`, `vite build`, and `ruff check .` (`32` backend + `1` frontend tests passed).
- **Next:** Step B4 — implement in-memory Prescription OCR scan pipeline (`POST /api/prescription/scan`) with Pillow preprocessing, Tesseract `eng+ben`, optional LLM cleanup flag, privacy guarantee, and Home upload UI.

## Step B4 — Prescription Scan Pipeline
- **Done:** Built in-memory `POST /api/prescription/scan` (magic-byte JPG/PNG/WEBP validation, 8 MB limit, EXIF rotation, grayscale, median denoise, adaptive threshold, `eng+ben` Tesseract, optional `LLM_CLEANUP` flag, zero disk/DB/log retention), fixed exact-vs-fuzzy score tie-breaking in `medicine_service.py`, and wired scan + sample-prescription demo into `HomePage` -> `ConfirmPage`.
- **Tested:** Passed `test_ocr.py` (format/magic-byte rejection, 8 MB limit, 3-medicine extraction, DB/log zero-persistence proof) and `ruff check .` (`36` backend + `1` frontend tests passed).
- **Next:** Step B5 — implement Crowd Reports (`POST /api/reports/crowd`) with 10-min anti-abuse + rate limiting and "Found it" / "Not there" UI on Pharmacy detail, then tag `v0.2`.

## Step B5 — Crowd Reports & Phase B Tag
- **Done:** Built `POST /api/reports/crowd` with 10-min per-session anti-abuse + crowd-only confidence cap (`0.55`), added "Found it" / "Not there" + Hold actions on `PharmacyDetailPage`.
- **Tested:** Passed `test_crowd_reports.py` (capped confidence, 10-min 429 cooldown, opposing report drop), `vitest`, `tsc`, `vite build`, and `ruff check .` (`37` backend + `1` frontend tests passed).
- **Next:** Phase C Step C1 — implement Pharmacy Join onboarding, Admin approval flow (`ADMIN_TOKEN`), and Reliable badge (`>=80%` agreement over `>=10` points).

## Steps C1–C4 — Trust, Demand Insights, PWA Offline, Security Hardening
- **Done:** Built public `POST /api/pharmacies/join` + `/join` map-pin form, `ADMIN_TOKEN` `/api/admin/pharmacies` approve/reject + `/admin`, `GET /api/admin/insights` + `/admin/insights`, `/privacy` page, `public/sw.js` offline app-shell caching + cached last search, and tightened security headers + `Cache-Control: no-store` on sensitive endpoints.
- **Tested:** Passed `test_admin_and_join.py`, `test_security.py` (headers, zero phone logging, rate limit 429 enforcement), `vitest`, `tsc`, `vite build`, `ruff check .` (`43` backend tests passed, `89%` service coverage).
- **Next:** Phase D Step D1 — expand frontend component tests (Hold flow, Verify now, Confirm list, EN/BN across pages), add scripted E2E happy-path verification, and perform a full hackathon-judge review & polish pass.

## Step D1 — Testing and Judge Review
- **Done:** Fixed judge-review findings (added `rx_required` warning on `ConfirmPage`, prioritized stale pharmacies first in `Verify now`, added `/admin` and `/admin/insights` footer links), wrote `test_e2e_happy_path.py`, `scripts/e2e_demo_check.py`, and `PhaseBAndI18n.test.tsx`.
- **Tested:** Passed all 45 backend tests (`90%` service coverage), `ruff check .`, `tsc --noEmit`, 4 Vitest component/i18n-parity tests, and `vite build`.
- **Next:** Step D2 — write final `README.md`, `DEMO.md`, `PITCH.md`, and `DEPLOY.md`, run final verification, and tag `v1.0`.

## Step D2 — Docs, Demo, Pitch, Deploy & Release Tag v1.0
- **Done:** Authored complete `README.md` (with Mermaid architecture, confidence formula, Decisions, honest limitations, future work), `DEMO.md` (2-minute script + backup plan), `PITCH.md` (5-min pitch, 6-slide outline, criteria table, 5 judge Q&A), and `DEPLOY.md` (free-tier + `DISTANCE_BACKEND=haversine` notes).
- **Tested:** Verified `docker compose config --quiet`, `alembic upgrade head` -> `seed_data --demo-reset` -> live Uvicorn `/api/health`, `/api/medicines/suggest`, and `/api/search`, plus `45` backend pytest (`90%` service coverage), `ruff check .`, `tsc --noEmit`, `4` Vitest tests, and `vite build`.
- **Next:** Ready to demo from tag `v1.0` (`docker compose up` + `make demo-reset`).
