# Deployment Guide

## Docker Compose (Primary)
```bash
cp .env.example .env
docker compose up --build -d
make seed
```
Services: `postgres` (5432), `redis` (6379), `backend` (8000), `worker`, `beat`, `frontend` (5173), `nginx` (80).

## Kubernetes
Manifests are provided in `infra/k8s/` (`backend-deployment.yaml`, `worker-deployment.yaml`, `redis.yaml`, `ingress.yaml`). Create a `railmitra-secrets` Secret from `.env` before applying.

## Monitoring
- Prometheus scrape config: `infra/monitoring/prometheus.yml` (`/api/v1/metrics`).
- Grafana dashboard: `infra/monitoring/grafana_dashboard.json`.
