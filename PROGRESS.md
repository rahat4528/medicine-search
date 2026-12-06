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
