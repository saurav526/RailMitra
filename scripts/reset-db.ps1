docker compose exec backend alembic downgrade base
docker compose exec backend alembic upgrade head
docker compose exec backend python /data/pipeline/run_pipeline.py
