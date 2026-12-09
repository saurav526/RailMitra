"""Step 5: Idempotently upsert cleaned datasets into PostgreSQL in one transaction."""

import logging
import sys
from datetime import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if BACKEND_DIR.exists() and str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
elif Path("/app").exists() and "/app" not in sys.path:
    sys.path.insert(0, "/app")

import app.models  # noqa: E401, F401
from app.config import get_settings  # noqa: E402
from app.db.session import Base  # noqa: E402
from app.models.route import Route  # noqa: E402
from app.models.station import Station, StationAlias  # noqa: E402
from app.models.train import Train, TrainAlias  # noqa: E402

logger = logging.getLogger("pipeline.load_to_db")
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"


def _to_sync_db_url(url: str) -> str:
    """Convert async SQLAlchemy URLs to sync driver URLs for batch loading."""
    if url.startswith("postgresql+asyncpg://"):
        return url.replace("postgresql+asyncpg://", "postgresql+psycopg2://", 1)
    if url.startswith("sqlite+aiosqlite://"):
        return url.replace("sqlite+aiosqlite://", "sqlite://", 1)
    return url


def _parse_time(val: object) -> time | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() == "none":
        return None
    hh, mm = s.split(":")
    return time(hour=int(hh), minute=int(mm))


def _parse_optional_float(val: object) -> float | None:
    if val is None or pd.isna(val):
        return None
    return float(val)


def load_to_db(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    db_url: str | None = None,
    dry_run: bool = False,
) -> dict[str, dict[str, int]]:
    """Upsert stations, trains, routes, and aliases in a single transaction."""
    stations_df = pd.read_parquet(processed_dir / "stations_clean.parquet")
    trains_df = pd.read_parquet(processed_dir / "trains_clean.parquet")
    schedules_df = pd.read_parquet(processed_dir / "schedules_clean.parquet")
    station_aliases_df = pd.read_parquet(processed_dir / "station_aliases_clean.parquet")
    train_aliases_df = pd.read_parquet(processed_dir / "train_aliases_clean.parquet")

    if dry_run:
        return {
            "stations": {"inserted": 0, "updated": len(stations_df)},
            "trains": {"inserted": 0, "updated": len(trains_df)},
            "routes": {"inserted": 0, "updated": len(schedules_df)},
            "station_aliases": {"inserted": 0, "updated": len(station_aliases_df)},
            "train_aliases": {"inserted": 0, "updated": len(train_aliases_df)},
        }

    url = _to_sync_db_url(db_url or get_settings().DATABASE_URL)
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(engine)

    counts: dict[str, dict[str, int]] = {
        "stations": {"inserted": 0, "updated": 0},
        "trains": {"inserted": 0, "updated": 0},
        "routes": {"inserted": 0, "updated": 0},
        "station_aliases": {"inserted": 0, "updated": 0},
        "train_aliases": {"inserted": 0, "updated": 0},
    }

    with Session(engine) as session, session.begin():
        # 1. Stations
        existing_stations = {s.code: s for s in session.scalars(select(Station)).all()}
        for _, row in stations_df.iterrows():
            code = str(row["code"])
            obj = existing_stations.get(code)
            if obj is None:
                session.add(
                    Station(
                        code=code,
                        name=str(row["name"]),
                        name_hi=str(row["name_hi"]),
                        name_mr=str(row["name_mr"]),
                        state=str(row["state"]),
                        zone=str(row["zone"]),
                        latitude=_parse_optional_float(row["latitude"]),
                        longitude=_parse_optional_float(row["longitude"]),
                        is_junction=bool(row["is_junction"]),
                    )
                )
                counts["stations"]["inserted"] += 1
            else:
                obj.name = str(row["name"])
                obj.name_hi = str(row["name_hi"])
                obj.name_mr = str(row["name_mr"])
                obj.state = str(row["state"])
                obj.zone = str(row["zone"])
                obj.latitude = _parse_optional_float(row["latitude"])
                obj.longitude = _parse_optional_float(row["longitude"])
                obj.is_junction = bool(row["is_junction"])
                counts["stations"]["updated"] += 1
        session.flush()

        # 2. Trains
        existing_trains = {t.number: t for t in session.scalars(select(Train)).all()}
        for _, row in trains_df.iterrows():
            num = str(row["number"])
            classes = [c.strip() for c in str(row["classes_available"]).split("|") if c.strip()]
            obj = existing_trains.get(num)
            if obj is None:
                session.add(
                    Train(
                        number=num,
                        name=str(row["name"]),
                        name_hi=str(row["name_hi"]),
                        type=str(row["type"]),
                        source_code=str(row["source_code"]),
                        destination_code=str(row["destination_code"]),
                        runs_on=str(row["runs_on"]),
                        classes_available=classes,
                        avg_speed_kmph=float(row["avg_speed_kmph"]),
                    )
                )
                counts["trains"]["inserted"] += 1
            else:
                obj.name = str(row["name"])
                obj.name_hi = str(row["name_hi"])
                obj.type = str(row["type"])
                obj.source_code = str(row["source_code"])
                obj.destination_code = str(row["destination_code"])
                obj.runs_on = str(row["runs_on"])
                obj.classes_available = classes
                obj.avg_speed_kmph = float(row["avg_speed_kmph"])
                counts["trains"]["updated"] += 1
        session.flush()

        valid_station_codes = {str(c) for c in stations_df["code"]}
        valid_train_numbers = {str(n) for n in trains_df["number"]}

        # 3. Routes
        existing_routes = {
            (r.train_number, r.stop_sequence): r for r in session.scalars(select(Route)).all()
        }
        for _, row in schedules_df.iterrows():
            key = (str(row["train_number"]), int(row["stop_sequence"]))
            plat = None if pd.isna(row["default_platform"]) else str(row["default_platform"])
            obj = existing_routes.get(key)
            if obj is None:
                session.add(
                    Route(
                        train_number=key[0],
                        station_code=str(row["station_code"]),
                        stop_sequence=key[1],
                        arrival_time=_parse_time(row["arrival_time"]),
                        departure_time=_parse_time(row["departure_time"]),
                        day_offset=int(row["day_offset"]),
                        distance_km=float(row["distance_km"]),
                        halt_minutes=int(row["halt_minutes"]),
                        default_platform=plat,
                    )
                )
                counts["routes"]["inserted"] += 1
            else:
                obj.station_code = str(row["station_code"])
                obj.arrival_time = _parse_time(row["arrival_time"])
                obj.departure_time = _parse_time(row["departure_time"])
                obj.day_offset = int(row["day_offset"])
                obj.distance_km = float(row["distance_km"])
                obj.halt_minutes = int(row["halt_minutes"])
                obj.default_platform = plat
                counts["routes"]["updated"] += 1
        session.flush()

        # 4. Station Aliases
        existing_stn_aliases = {sa.alias: sa for sa in session.scalars(select(StationAlias)).all()}
        skipped_stn_codes: set[str] = set()
        for _, row in station_aliases_df.iterrows():
            alias = str(row["alias"])
            code = str(row["station_code"])
            if code not in valid_station_codes:
                skipped_stn_codes.add(code)
                continue
            obj = existing_stn_aliases.get(alias)
            if obj is None:
                session.add(StationAlias(alias=alias, station_code=code))
                counts["station_aliases"]["inserted"] += 1
            else:
                obj.station_code = code
                counts["station_aliases"]["updated"] += 1
        if skipped_stn_codes:
            logger.warning(
                "Skipped station_aliases for unseeded station_code(s): %s",
                sorted(skipped_stn_codes),
            )
        session.flush()

        # 5. Train Aliases
        existing_trn_aliases = {
            (ta.alias, ta.train_number): ta for ta in session.scalars(select(TrainAlias)).all()
        }
        skipped_trn_numbers: set[str] = set()
        for _, row in train_aliases_df.iterrows():
            key = (str(row["alias"]), str(row["train_number"]))
            if key[1] not in valid_train_numbers:
                skipped_trn_numbers.add(key[1])
                continue
            if key not in existing_trn_aliases:
                session.add(TrainAlias(alias=key[0], train_number=key[1]))
                counts["train_aliases"]["inserted"] += 1
            else:
                counts["train_aliases"]["updated"] += 1
        if skipped_trn_numbers:
            logger.warning(
                "Skipped train_aliases for unseeded train_number(s): %s",
                sorted(skipped_trn_numbers),
            )

    engine.dispose()
    logger.info("DB load complete: %s", counts)
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    summary = load_to_db()
    print(f"[05_load_to_db] Summary: {summary}")


if __name__ == "__main__":
    main()
