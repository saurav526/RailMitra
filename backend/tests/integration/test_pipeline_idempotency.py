"""Pipeline idempotency test: running load_to_db twice keeps row counts identical."""

import importlib
import sys
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models import Route, Station, StationAlias, Train, TrainAlias

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

load_mod = importlib.import_module("05_load_to_db")


def test_pipeline_load_is_idempotent(tmp_path: Path) -> None:
    """Running load_to_db twice on the same database produces zero duplicate rows."""
    db_file = tmp_path / "idempotency.db"
    db_url = f"sqlite:///{db_file}"

    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    engine.dispose()

    first = load_mod.load_to_db(db_url=db_url)
    assert first["stations"]["inserted"] >= 60
    assert first["trains"]["inserted"] >= 25

    second = load_mod.load_to_db(db_url=db_url)
    assert second["stations"]["inserted"] == 0
    assert second["trains"]["inserted"] == 0
    assert second["routes"]["inserted"] == 0
    assert second["station_aliases"]["inserted"] == 0
    assert second["train_aliases"]["inserted"] == 0

    engine = create_engine(db_url)
    with Session(engine) as session:
        assert session.scalar(select(func.count(Station.code))) == first["stations"]["inserted"]
        assert session.scalar(select(func.count(Train.number))) == first["trains"]["inserted"]
        assert session.scalar(select(func.count(Route.id))) == first["routes"]["inserted"]
        assert (
            session.scalar(select(func.count(StationAlias.id)))
            == first["station_aliases"]["inserted"]
        )
        assert (
            session.scalar(select(func.count(TrainAlias.id)))
            == first["train_aliases"]["inserted"]
        )
    engine.dispose()
