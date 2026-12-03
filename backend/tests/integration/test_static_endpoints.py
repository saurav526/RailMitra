"""Integration tests for Phase 2 read-only station and train endpoints."""

import importlib
import sys
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import Base, get_db
from app.main import app

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

load_mod = importlib.import_module("05_load_to_db")


class _SyncAsAsyncSession:
    def __init__(self, sync_session: Session) -> None:
        self._s = sync_session

    async def get(self, entity: Any, ident: Any) -> Any:
        return self._s.get(entity, ident)

    async def scalar(self, stmt: Any) -> Any:
        return self._s.scalar(stmt)

    async def scalars(self, stmt: Any) -> Any:
        return self._s.scalars(stmt)

    async def execute(self, stmt: Any) -> Any:
        return self._s.execute(stmt)


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    db_file = tmp_path_factory.mktemp("api_db") / "api.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    load_mod.load_to_db(db_url=db_url)

    async def _override_get_db() -> AsyncGenerator[_SyncAsAsyncSession, None]:
        with Session(engine) as session:
            yield _SyncAsAsyncSession(session)

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


def test_station_search_and_get(client: TestClient) -> None:
    resp = client.get("/api/v1/stations/search", params={"q": "bombay cst"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert data[0]["station"]["code"] == "CSMT"

    resp_get = client.get("/api/v1/stations/PUNE")
    assert resp_get.status_code == 200
    assert resp_get.json()["code"] == "PUNE"

    resp_404 = client.get("/api/v1/stations/UNKNOWN99")
    assert resp_404.status_code == 404


def test_train_get_and_route(client: TestClient) -> None:
    resp = client.get("/api/v1/trains/12951")
    assert resp.status_code == 200
    train = resp.json()
    assert train["number"] == "12951"
    assert train["source_code"] == "BCT"
    assert train["destination_code"] == "NDLS"

    route_resp = client.get("/api/v1/trains/12951/route")
    assert route_resp.status_code == 200
    route_data = route_resp.json()
    assert route_data["train"]["number"] == "12951"
    assert len(route_data["stops"]) == 7
    assert route_data["stops"][0]["station_code"] == "BCT"
    assert route_data["stops"][-1]["station_code"] == "NDLS"
    assert route_data["stops"][-1]["day_offset"] == 1


def test_trains_between_stations(client: TestClient) -> None:
    # Using alias 'poona' -> PUNE and 'CSMT' on a Thursday (2026-12-03)
    resp = client.get(
        "/api/v1/trains/between",
        params={"from": "poona", "to": "CSMT", "date": "2026-12-03"},
    )
    assert resp.status_code == 200
    items = resp.json()
    numbers = {item["train"]["number"] for item in items}
    assert "12124" in numbers

    # Mumbai (BCT) to Delhi (NDLS)
    resp_del = client.get(
        "/api/v1/trains/between",
        params={"from": "BCT", "to": "NDLS", "date": "2026-12-03"},
    )
    assert resp_del.status_code == 200
    del_numbers = {item["train"]["number"] for item in resp_del.json()}
    assert "12951" in del_numbers
