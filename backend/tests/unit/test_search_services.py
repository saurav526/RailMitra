"""Unit tests for station/train alias resolution and fuzzy search."""

import asyncio
import importlib
import sys
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import Base
from app.services.station_service import get_station_by_code, search_stations
from app.services.train_service import search_trains

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

load_mod = importlib.import_module("05_load_to_db")


class _SyncAsAsyncSession:
    """Minimal async wrapper over a sync SQLAlchemy Session for host unit tests."""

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
def seeded_session(tmp_path_factory: pytest.TempPathFactory) -> _SyncAsAsyncSession:
    db_file = tmp_path_factory.mktemp("search_db") / "search.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    load_mod.load_to_db(db_url=db_url)
    session = Session(engine)
    yield _SyncAsAsyncSession(session)
    session.close()
    engine.dispose()


def test_station_alias_resolution(seeded_session: _SyncAsAsyncSession) -> None:
    stn = asyncio.run(get_station_by_code(seeded_session, "bombay"))  # type: ignore[arg-type]
    assert stn is not None
    assert stn.code == "CSMT"

    poona = asyncio.run(get_station_by_code(seeded_session, "poona"))  # type: ignore[arg-type]
    assert poona is not None
    assert poona.code == "PUNE"


def test_station_fuzzy_search_queries(seeded_session: _SyncAsAsyncSession) -> None:
    cst_matches = asyncio.run(search_stations(seeded_session, "bombay cst"))  # type: ignore[arg-type]
    assert cst_matches
    assert cst_matches[0].station.code == "CSMT"
    assert cst_matches[0].score >= 60.0

    pune_matches = asyncio.run(search_stations(seeded_session, "pune jn"))  # type: ignore[arg-type]
    assert pune_matches
    assert pune_matches[0].station.code == "PUNE"


def test_train_fuzzy_search_with_typo(seeded_session: _SyncAsAsyncSession) -> None:
    raj_matches = asyncio.run(search_trains(seeded_session, "rajdhani"))  # type: ignore[arg-type]
    assert raj_matches
    assert raj_matches[0].train.number == "12951"

    typo_matches = asyncio.run(search_trains(seeded_session, "mumbai rajdhni"))  # type: ignore[arg-type]
    assert typo_matches
    assert typo_matches[0].train.number == "12951"
