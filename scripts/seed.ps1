docker compose exec backend alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
docker compose exec backend python /data/pipeline/run_pipeline.py
