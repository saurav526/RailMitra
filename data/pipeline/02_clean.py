"""Step 2: Clean, normalize, deduplicate, and save processed Parquet files."""

import json
import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger("pipeline.clean")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw"
DEFAULT_NLU_DIR = REPO_ROOT / "data" / "nlu"
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"


def _normalize_time_str(val: object) -> str | None:
    """Normalize HH:MM(:SS) strings to HH:MM, or None if missing."""
    if pd.isna(val):
        return None
    s = str(val).strip()
    if not s:
        return None
    parts = s.split(":")
    if len(parts) >= 2:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    return s


def _time_to_minutes(time_str: object) -> int | None:
    if time_str is None or (isinstance(time_str, float) and pd.isna(time_str)):
        return None
    s = str(time_str).strip()
    if not s or s.lower() == "none":
        return None
    hh, mm = s.split(":")
    return int(hh) * 60 + int(mm)


def clean_data(
    raw_dir: Path = DEFAULT_RAW_DIR,
    nlu_dir: Path = DEFAULT_NLU_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    dry_run: bool = False,
) -> dict[str, int]:
    """Clean raw datasets and write Parquet files to data/processed/."""
    stations_df = pd.read_csv(raw_dir / "stations.csv", dtype={"code": str})
    trains_df = pd.read_csv(
        raw_dir / "trains.csv",
        dtype={"number": str, "runs_on": str, "source_code": str, "destination_code": str},
    )
    schedules_df = pd.read_csv(
        raw_dir / "schedules.csv",
        dtype={"train_number": str, "station_code": str, "default_platform": str},
    )

    # Clean stations
    stations_df["code"] = stations_df["code"].str.strip().str.upper()
    stations_df["name"] = stations_df["name"].str.strip()
    stations_df["name_hi"] = stations_df["name_hi"].fillna("").astype(str).str.strip()
    stations_df["name_mr"] = stations_df["name_mr"].fillna("").astype(str).str.strip()
    stations_df.loc[stations_df["name_hi"] == "", "name_hi"] = stations_df["name"]
    stations_df.loc[stations_df["name_mr"] == "", "name_mr"] = stations_df["name_hi"]
    stations_df["state"] = stations_df["state"].str.strip()
    stations_df["zone"] = stations_df["zone"].str.strip().str.upper()
    stations_df["is_junction"] = stations_df["is_junction"].astype(bool)
    stations_df = stations_df.drop_duplicates(subset=["code"], keep="first").reset_index(drop=True)

    # Clean trains
    trains_df["number"] = trains_df["number"].str.strip().str.zfill(5)
    trains_df["name"] = trains_df["name"].str.strip()
    trains_df["name_hi"] = trains_df["name_hi"].fillna("").astype(str).str.strip()
    trains_df.loc[trains_df["name_hi"] == "", "name_hi"] = trains_df["name"]
    trains_df["type"] = trains_df["type"].str.strip()
    trains_df["source_code"] = trains_df["source_code"].str.strip().str.upper()
    trains_df["destination_code"] = trains_df["destination_code"].str.strip().str.upper()
    trains_df["runs_on"] = trains_df["runs_on"].str.strip().str.zfill(7)
    trains_df["classes_available"] = trains_df["classes_available"].fillna("").str.strip()
    trains_df["avg_speed_kmph"] = trains_df["avg_speed_kmph"].astype(float)
    trains_df = trains_df.drop_duplicates(subset=["number"], keep="first").reset_index(drop=True)

    # Clean schedules & resolve midnight wraps if day_offset is missing
    schedules_df["train_number"] = schedules_df["train_number"].str.strip().str.zfill(5)
    schedules_df["station_code"] = schedules_df["station_code"].str.strip().str.upper()
    schedules_df["stop_sequence"] = schedules_df["stop_sequence"].astype(int)
    schedules_df["arrival_time"] = schedules_df["arrival_time"].apply(_normalize_time_str)
    schedules_df["departure_time"] = schedules_df["departure_time"].apply(_normalize_time_str)
    schedules_df["distance_km"] = schedules_df["distance_km"].astype(float)
    schedules_df["halt_minutes"] = schedules_df["halt_minutes"].fillna(0).astype(int)
    schedules_df["default_platform"] = (
        schedules_df["default_platform"].fillna("").astype(str).str.strip()
    )
    schedules_df.loc[schedules_df["default_platform"] == "", "default_platform"] = None

    schedules_df = (
        schedules_df.drop_duplicates(subset=["train_number", "stop_sequence"], keep="first")
        .sort_values(["train_number", "stop_sequence"])
        .reset_index(drop=True)
    )

    if "day_offset" not in schedules_df.columns:
        schedules_df["day_offset"] = 0
    else:
        schedules_df["day_offset"] = schedules_df["day_offset"].fillna(-1).astype(int)

    # Fill missing day_offset by detecting midnight wrap per train
    resolved_offsets: list[int] = []
    for _, group in schedules_df.groupby("train_number", sort=False):
        current_day = 0
        prev_min: int | None = None
        for _, row in group.iterrows():
            explicit = int(row["day_offset"])
            arr_m = _time_to_minutes(row["arrival_time"])
            dep_m = _time_to_minutes(row["departure_time"])
            ref_m = arr_m if arr_m is not None else dep_m
            if explicit >= 0:
                current_day = explicit
            else:
                if ref_m is not None and prev_min is not None and ref_m < prev_min:
                    current_day += 1
                # Overnight halt (arr > dep at same stop): store departure day as day_offset
                if arr_m is not None and dep_m is not None and dep_m < arr_m:
                    current_day += 1
            resolved_offsets.append(current_day)
            if dep_m is not None:
                prev_min = dep_m
            elif arr_m is not None:
                prev_min = arr_m
    schedules_df["day_offset"] = resolved_offsets

    # Clean aliases
    with (nlu_dir / "station_aliases.json").open(encoding="utf-8-sig") as f:
        station_aliases_raw: dict[str, str] = json.load(f)
    station_aliases_df = pd.DataFrame(
        [
            {"alias": k.strip().lower(), "station_code": v.strip().upper()}
            for k, v in station_aliases_raw.items()
            if k.strip() and v.strip()
        ]
    ).drop_duplicates(subset=["alias"], keep="first")

    with (nlu_dir / "train_aliases.json").open(encoding="utf-8-sig") as f:
        train_aliases_raw: dict[str, str] = json.load(f)
    train_aliases_df = pd.DataFrame(
        [
            {"alias": k.strip().lower(), "train_number": str(v).strip().zfill(5)}
            for k, v in train_aliases_raw.items()
            if k.strip() and str(v).strip()
        ]
    ).drop_duplicates(subset=["alias", "train_number"], keep="first")

    counts = {
        "stations": len(stations_df),
        "trains": len(trains_df),
        "schedules": len(schedules_df),
        "station_aliases": len(station_aliases_df),
        "train_aliases": len(train_aliases_df),
    }

    if not dry_run:
        processed_dir.mkdir(parents=True, exist_ok=True)
        stations_df.to_parquet(processed_dir / "stations_clean.parquet", index=False)
        trains_df.to_parquet(processed_dir / "trains_clean.parquet", index=False)
        schedules_df.to_parquet(processed_dir / "schedules_clean.parquet", index=False)
        station_aliases_df.to_parquet(processed_dir / "station_aliases_clean.parquet", index=False)
        train_aliases_df.to_parquet(processed_dir / "train_aliases_clean.parquet", index=False)
        logger.info("Wrote cleaned Parquet files to %s: %s", processed_dir, counts)
    else:
        logger.info("[dry-run] Cleaned counts: %s", counts)

    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    counts = clean_data()
    print(f"[02_clean] Cleaned rows: {counts}")


if __name__ == "__main__":
    main()
