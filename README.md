# Medicine Search — Oushudh Khoj (ওষুধ খোঁজ)

> **Know before you go. Find which nearby pharmacy actually has your medicine in stock.**

## The Problem

In Bangladesh, most pharmacies are independent shops with no shared inventory system. A patient leaving a clinic or hospital with a prescription routinely visits 3–5 shops before finding every medicine—wasting time, rickshaw/CNG fare, and critical minutes at night or for a sick child. Because no universal live POS stock API exists across neighborhood pharmacies, pretending to show "100% live stock" would be dishonest and dangerous.

## The Solution

**Oushudh Khoj** shows **honest, time-decayed availability confidence** instead of fake certainty:
- **Search or Scan:** Type brand/generic names (English or Bangla) or upload/photograph a prescription (processed strictly in memory, never saved, always confirmed by the patient before searching).
- **Confidence & Freshness:** Every medicine at every nearby pharmacy displays when it was last confirmed (`Confirmed 12 min ago`, `Not updated today`) and by whom (`Owner`, `Live ping`, `Stock sheet`, `Visitor report`).
- **Smart Ranking & 2-Pharmacy Split:** Ranks pharmacies by full coverage, confidence, open-now status (`Asia/Dhaka`), and distance (`PostGIS` or `Haversine` fallback)—and suggests the best 2-pharmacy split if no single shop has everything.
- **Live Verification & Hold Requests:** Tap **Verify now** to ping stale pharmacies via Telegram or the built-in `/sim` chat simulator, or send a 30-minute **Hold Request** (`"Request to hold. The pharmacy will confirm."`).

---

## Architecture

```mermaid
flowchart LR
    Patient["Patient PWA (React + Vite + Leaflet + EN/BN)"]
    API["FastAPI Backend + SlowAPI Rate Limiter"]
    OCR["In-Memory OCR (Pillow + Tesseract eng+ben)"]
    Search["Search, Confidence & Split Engine"]
    PG["PostgreSQL 16 + PostGIS / Haversine"]
    Dash["Pharmacy Dashboard (/dashboard + CSV)"]
    Sim["Pharmacy Simulator (/sim) & Telegram Bot"]
    Admin["Admin Approvals & Demand Insights (/admin)"]

    Patient -->|"Suggest, Search, Hold, Verify Now"| API
    Patient -->|"Upload Rx (RAM only)"| OCR
    OCR -->|"Candidate Medicines (Confirm First)"| Patient
    API --> Search
    Search --> PG
    Dash -->|"1-Tap Stock & Bulk CSV"| API
    API <-->|"Live Pings & Hold Confirmations"| Sim
    Admin -->|"Approve Pharmacies & View 1km Shortages"| API
```

---

## 5-Minute Setup

### Option 1: Docker Compose (Recommended)

1. Copy environment template:
   ```bash
   cp .env.example .env
   ```
2. Start PostgreSQL 16 + PostGIS, FastAPI backend, and Nginx/React frontend:
   ```bash
   make up
   ```
3. Run Alembic migrations and seed 84 sample medicines + 20 simulated Dhaka pharmacies:
   ```bash
   make seed
   ```
4. Open the app:
   - **Patient PWA:** http://localhost:3000
   - **Pharmacy Simulator (`/sim`):** http://localhost:3000/sim
   - **Pharmacy Dashboard (`/dashboard`):** http://localhost:3000/dashboard (quick demo tokens: `demo-pharmacy-1`, `demo-pharmacy-2`, `demo-pharmacy-4`)
   - **Admin & Insights (`/admin`):** http://localhost:3000/admin (default dev token in `.env.example`: `dev-admin-token-change-in-prod`)
   - **Backend API Docs:** http://localhost:8000/docs

### Option 2: Local Dev Without Docker (Haversine Fallback)

```bash
cd backend
python -m venv .venv
# Activate venv, then:
pip install -r requirements.txt
set DATABASE_URL=sqlite:///./medicine_search_dev.db
set DISTANCE_BACKEND=haversine
alembic upgrade head
python -m seed.seed_data --demo-reset
uvicorn app.main:app --reload --port 8000
```

In a second terminal:
```bash
cd frontend
npm install
npm run dev
```

### Useful Makefile Commands
- `make up` — Build and start all containers
- `make down` — Stop containers
- `make seed` — Apply migrations and seed database (idempotent)
- `make demo-reset` — Reset holds/pings/events and restore the scripted 3-medicine demo scenario
- `make import-medicines FILE=path/to/verified.csv` — Replace/update medicines from a verified CSV
- `make test` — Run backend `pytest` with service coverage and frontend `vitest`
- `make lint` — Run `ruff check` and TypeScript `tsc --noEmit`

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://medicine:medicine@db:5432/medicine_search` | SQLAlchemy DB URL |
| `DISTANCE_BACKEND` | `postgis` | `postgis` (ST_DWithin/ST_Distance) or `haversine` (plain SQL fallback) |
| `DEFAULT_CENTER_LAT` / `LNG` | `23.7925` / `90.4143` | Default search center (Gulshan, Dhaka) |
| `DEFAULT_RADIUS_M` / `MAX_RADIUS_M` | `3000` / `15000` | Default and maximum search radius in meters |
| `TIMEZONE` | `Asia/Dhaka` | Timezone for open/closed hours calculations |
| `OCR_LANGUAGES` | `eng+ben` | Tesseract languages |
| `LLM_CLEANUP` / `LLM_API_KEY` | `false` / empty | Optional OCR line clean-up (app works 100% without it) |
| `TELEGRAM_BOT_TOKEN` | empty | Optional Telegram Bot API token (`/sim` works without it) |
| `ADMIN_TOKEN` | `dev-admin-token-change-in-prod` | Token for `/admin` approvals & `/admin/insights` |
| `RATE_LIMIT_ENABLED` | `true` | SlowAPI rate limiting toggle |

---

## How the Stock-Confidence Score Works

For each `(pharmacy, medicine)` pair, reports from the last **48 hours** are scored using source trust weights and exponential time decay (6-hour half-life):

- **Source weights:** `owner_dashboard = 1.0`, `ping_reply = 0.9`, `csv_upload = 0.85`, `crowd = 0.5`
- **Decay:** $\text{weight} \times 0.5^{(\text{age\_hours} / 6)}$
- **Status sign:** `in_stock = +1.0`, `low = +0.4`, `out_of_stock = -1.0`
- **Score:** $\frac{\sum \text{sign} \times \text{weight} \times \text{decay}}{\sum \text{weight} \times \text{decay}}$
- **Classification:**
  - `score >= 0.6` -> **Likely in stock**
  - `score <= -0.6` -> **Likely out**
  - Otherwise -> **Unconfirmed**
  - No reports in 48h -> **No data**
- **Anti-abuse rules:**
  1. At most **1 crowd report per session per `(pharmacy, medicine)` every 10 minutes**.
  2. **Crowd-only cap:** Crowd reports alone are capped at `0.55`, so visitors alone can never produce a high-confidence `"Likely in stock"` badge.
  3. **Source deduplication:** Only the latest report per pharmacy-side source (`owner_dashboard`, `ping_reply`, `csv_upload`) counts in the window so an owner toggling stock in `/dashboard` updates search confidence immediately.

---

## Decisions

- **Workspace root as repo root:** Placed `backend/`, `frontend/`, `docker-compose.yml`, `Makefile`, and `.env.example` directly in the workspace root so `docker compose up` and `make seed` run immediately.
- **Dual distance backend (`postgis` + `haversine`):** Implemented `DistanceBackend` supporting native PostGIS `Geography(POINT, 4326)` (`ST_DWithin`, `ST_Distance`) in Docker/Postgres and a SQL bounding-box + Haversine fallback when `DISTANCE_BACKEND=haversine` or running on hosts/SQLite without PostGIS.
- **Deterministic relative-time demo scenario:** `seed_data.py` generates all stock reports relative to current UTC time using a fixed RNG seed (`Random(42)`) and sets Pharmacy #3 (`Gulshan Avenue Medico`) as closed on today's `Asia/Dhaka` weekday so `make demo-reset` reliably reproduces "one has all 3, one has 2, one closed, one stale" at any hour of the day.
- **Plain HTTP Telegram integration + `/sim` parity:** Used lightweight `httpx` Telegram webhook/sendMessage calls instead of a polling worker so the backend stays stateless and `/sim` shares the exact same `ping_service` and `hold_service` code paths with zero external tokens.
- **Score scaling for exact vs fuzzy matches:** Scaled non-exact `rapidfuzz` ratios (`* 0.85`) and sorted by unclipped raw score so an exact brand name (`Azithrocin`) never ties with a shorter substring match (`Azin`) after adding strength/form bonuses.
- **Database portability for CI:** Used dialect-aware SQLAlchemy column variants (`Geography`/`String`, `JSONB`/`JSON`, `ARRAY`/`JSON`) with both `Upgrade` and `Downgrade` tested via Alembic `--sql` (PostgreSQL) and live execution (SQLite).

---

## Honest Limitations

1. **Sample Drug & Pharmacy Data:** `backend/seed/medicines.csv` (~84 medicines) and `backend/seed/pharmacies.csv` (20 simulated Gulshan/Dhaka pharmacies with fake `+88017000001xx` numbers) are **SAMPLE DATA ONLY**, not authoritative. Production use requires importing a verified drug registry (e.g., **DGDA** or **MedEx**) via `make import-medicines FILE=...`.
2. **OCR on Handwritten Prescriptions:** Tesseract (`eng+ben`) works well on printed prescriptions, but handwritten doctor prescriptions remain unreliable for OCR. The UI enforces a mandatory **Confirm & Edit** screen before searching and never auto-searches raw OCR output.
3. **No Live POS Inventory:** Because independent pharmacies do not expose live POS APIs, availability is probabilistic and always shows freshness timestamps plus *"Availability may be outdated. Please confirm with the pharmacy."*
4. **Single-Instance Rate Limiter:** SlowAPI uses in-memory storage, assuming a single API worker/instance (switch `storage_uri` to Redis for multi-worker horizontal scaling).

---

## Future Work

- **Verified Drug Registry Sync:** Scheduled sync with DGDA approved brand/generic/strength catalogs.
- **Direct Pharmacy POS & ERP Connectors:** Webhook/sync plugins for local pharmacy billing software so stock updates happen automatically at checkout.
- **Public-Health Shortage Heatmaps:** Expanding `/admin/insights` into district-level shortage alerts for DGDA and hospital supply chains using anonymous 1 km grid demand telemetry.
- **Verified Pharmacy Incentives:** Priority search placement and "Reliable" trust badges for pharmacies with consistently accurate hold confirmations.
