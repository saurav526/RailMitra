@echo off
docker compose exec backend alembic downgrade base || exit /b 1
docker compose exec backend alembic upgrade head || exit /b 1
docker compose exec backend python /data/pipeline/run_pipeline.py
