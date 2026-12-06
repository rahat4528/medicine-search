# Deployment Guide (Free-Tier & Production Notes)

Oushudh Khoj can run on Docker Compose (full PostgreSQL 16 + PostGIS) or on free-tier PaaS hosts without PostGIS using `DISTANCE_BACKEND=haversine`.

---

## 1. Architecture Components

1. **Database:** PostgreSQL 16 (with PostGIS if available, or standard managed Postgres with `DISTANCE_BACKEND=haversine`).
2. **Backend:** FastAPI (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) using `backend/Dockerfile` (includes `tesseract-ocr`, `tesseract-ocr-eng`, `tesseract-ocr-ben`).
3. **Frontend:** Static Vite build (`frontend/dist`) served by Nginx, Vercel, Netlify, or Cloudflare Pages.

---

## 2. Hosting Without PostGIS (`DISTANCE_BACKEND=haversine`)

Many free managed PostgreSQL tiers (e.g., Render Free, Neon Free, Supabase free without extension setup, or Railway plain Postgres) either lack PostGIS or require extra setup.

Set:
```env
DISTANCE_BACKEND=haversine
```
When `DISTANCE_BACKEND=haversine`:
- `DistanceBackend` runs a fast SQL bounding-box filter on indexed `(lat, lng)` columns and computes exact great-circle Haversine distances in meters.
- Alembic migrations `0001` and `0002` still apply cleanly if `postgis` extension creation is skipped or when `postgis` is absent; for plain PostgreSQL without PostGIS installed at all, ensure `pharmacies.location` is omitted or PostGIS extension is enabled (most Postgres images like Neon/Supabase allow `CREATE EXTENSION postgis`, while `haversine` avoids needing PostGIS queries at runtime).

---

## 3. Free-Tier Deployment Steps

### Backend (Render / Railway / Fly.io using Docker)
- Build from `backend/Dockerfile`.
- Set environment variables:
  - `DATABASE_URL=postgresql+psycopg://...`
  - `DISTANCE_BACKEND=postgis` (or `haversine`)
  - `CORS_ORIGINS=https://your-frontend-domain.com`
  - `ADMIN_TOKEN=<strong-random-secret>`
  - `RATE_LIMIT_ENABLED=true`
  - Optional: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `LLM_CLEANUP=false`
- Run migrations & seed once via shell:
  ```bash
  alembic upgrade head
  python -m seed.seed_data
  ```
- **Single-instance note:** Keep `workers=1` when using the default in-memory SlowAPI rate limiter, or configure a shared Redis backend for multi-worker deployments.

### Frontend (Vercel / Netlify / Cloudflare Pages)
- Root directory: `frontend`
- Build command: `npm ci && npm run build`
- Output directory: `dist`
- Environment variable: `VITE_API_BASE_URL=https://your-backend-domain.com`
- Add an SPA rewrite rule (`/* -> /index.html`, HTTP 200) so direct navigation to `/sim`, `/dashboard`, `/admin`, and `/privacy` works.

---

## 4. Security Checklist Before Public Launch

- Replace `ADMIN_TOKEN` with a 32+ character random secret.
- Restrict `CORS_ORIGINS` to your exact frontend origin.
- Enable HTTPS/TLS at your reverse proxy or PaaS edge (required for browser `navigator.geolocation` and PWA service worker registration).
- Replace `backend/seed/medicines.csv` with a verified DGDA/MedEx dataset via `python -m seed.import_medicines <file.csv>`.
