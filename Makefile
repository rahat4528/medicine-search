.PHONY: up down seed test lint logs

up:
	docker compose up --build -d

down:
	docker compose down

seed:
	docker compose exec backend alembic upgrade head
	docker compose exec backend python -m seed.seed_data

test:
	docker compose exec backend pytest -v
	cd frontend && npm test -- --run

lint:
	docker compose exec backend ruff check .
	cd frontend && npm run lint

logs:
	docker compose logs -f
