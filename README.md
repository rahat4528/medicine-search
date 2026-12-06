# Medicine Search (Oushudh Khoj / ওষুধ খোঁজ)

> **Know before you go.** Find which nearby pharmacy actually has your medicine in stock.

*Full documentation is finalized in Step 15.*

## Decisions

- **Workspace root as repo root:** Placed `backend/`, `frontend/`, `docker-compose.yml`, `Makefile`, and `.env.example` directly in the workspace root so `docker compose up` and `make seed` run without extra `cd` steps.
- **Database portability for CI/local testing:** Production and Docker Compose run PostgreSQL 16 + PostGIS (`postgis/postgis:16-3.4`) with native `Geography(POINT, 4326)`, `pg_trgm` GIN indexes, and `ARRAY` columns. SQLAlchemy dialect-aware column types also support SQLite in isolated unit tests when a Docker daemon is unavailable.
