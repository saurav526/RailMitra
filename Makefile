.PHONY: up down logs seed test lint format

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

seed:
	docker compose exec backend alembic upgrade head
	docker compose exec backend python /data/pipeline/run_pipeline.py

test:
	pytest backend/tests

lint:
	ruff check backend data ml

format:
	black backend data ml
	ruff check --fix backend data ml
