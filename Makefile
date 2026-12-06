.PHONY: up down seed demo-reset import-medicines test lint logs

up:
	docker compose up --build -d

down:
	docker compose down

seed:
	docker compose exec backend alembic upgrade head
	docker compose exec backend python -m seed.seed_data

demo-reset:
	docker compose exec backend alembic upgrade head
	docker compose exec backend python -m seed.seed_data --demo-reset

import-medicines:
	@test -n "$(FILE)" || (echo "Usage: make import-medicines FILE=path/to/medicines.csv" && exit 1)
	docker compose cp "$(FILE)" backend:/tmp/import_medicines.csv
	docker compose exec backend python -m seed.import_medicines /tmp/import_medicines.csv

test:
	docker compose exec backend pytest -v --cov=services --cov-report=term-missing
	cd frontend && npm test -- --run

lint:
	docker compose exec backend ruff check .
	cd frontend && npm run lint

logs:
	docker compose logs -f
