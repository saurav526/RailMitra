"""Step 1: Ingest raw CSV and JSON datasets and report row counts."""

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger("pipeline.ingest")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw"
DEFAULT_NLU_DIR = REPO_ROOT / "data" / "nlu"


def ingest_raw_data(
    raw_dir: Path = DEFAULT_RAW_DIR,
    nlu_dir: Path = DEFAULT_NLU_DIR,
) -> dict[str, Any]:
    """Load raw CSV and JSON files and return dataframes + counts."""
    stations_df = pd.read_csv(raw_dir / "stations.csv", dtype={"code": str})
    trains_df = pd.read_csv(
        raw_dir / "trains.csv",
        dtype={"number": str, "runs_on": str, "source_code": str, "destination_code": str},
    )
    schedules_df = pd.read_csv(
        raw_dir / "schedules.csv",
        dtype={"train_number": str, "station_code": str, "default_platform": str},
    )

    with (nlu_dir / "station_aliases.json").open(encoding="utf-8-sig") as f:
        station_aliases: dict[str, str] = json.load(f)

    with (nlu_dir / "train_aliases.json").open(encoding="utf-8-sig") as f:
        train_aliases: dict[str, str] = json.load(f)

    counts = {
        "stations": len(stations_df),
        "trains": len(trains_df),
        "schedules": len(schedules_df),
        "station_aliases": len(station_aliases),
        "train_aliases": len(train_aliases),
    }
    logger.info("Ingested raw data: %s", counts)

    return {
        "stations": stations_df,
        "trains": trains_df,
        "schedules": schedules_df,
        "station_aliases": station_aliases,
        "train_aliases": train_aliases,
        "counts": counts,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    result = ingest_raw_data()
    print(f"[01_ingest] Loaded: {result['counts']}")


if __name__ == "__main__":
    main()
