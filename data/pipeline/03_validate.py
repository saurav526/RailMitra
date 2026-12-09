"""Step 3: Validate cleaned datasets and fail loudly on any integrity errors."""

import json
import logging
import sys
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger("pipeline.validate")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"

INDIA_LAT_MIN, INDIA_LAT_MAX = 6.0, 37.5
INDIA_LON_MIN, INDIA_LON_MAX = 68.0, 97.5


MAX_OVERNIGHT_HALT_MINUTES = 360


def _resolve_stop_minutes(
    day: int,
    arr_m: int | None,
    dep_m: int | None,
    halt_minutes: int | None,
    prev_abs_min: int | None,
) -> tuple[int | None, int | None]:
    """Compute absolute (arrival, departure) minutes, supporting overnight halts.

    When a stop arrives before midnight (e.g. 23:55) and departs after midnight
    (e.g. 00:05) with `day_offset` recorded on the departure day (`day > 0`),
    arrival belongs to `day - 1` if it follows `prev_abs_min` and has a valid
    overnight halt duration.
    """
    arr_abs = day * 1440 + arr_m if arr_m is not None else None
    dep_abs = day * 1440 + dep_m if dep_m is not None else None

    if arr_m is not None and dep_m is not None and dep_m < arr_m and day > 0:
        wrapped_halt = (1440 - arr_m) + dep_m
        prev_day_arr_abs = (day - 1) * 1440 + arr_m
        arr_follows_prev = prev_abs_min is None or prev_day_arr_abs >= prev_abs_min
        halt_consistent = halt_minutes is None or halt_minutes <= 0 or halt_minutes == wrapped_halt
        if arr_follows_prev and wrapped_halt <= MAX_OVERNIGHT_HALT_MINUTES and halt_consistent:
            arr_abs = prev_day_arr_abs

    return arr_abs, dep_abs


def _time_to_minutes(val: object) -> int | None:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() == "none":
        return None
    hh, mm = s.split(":")
    return int(hh) * 60 + int(mm)


def validate_dataframes(
    stations_df: pd.DataFrame,
    trains_df: pd.DataFrame,
    schedules_df: pd.DataFrame,
) -> dict[str, Any]:
    """Run all schema and domain sanity checks. Returns a validation report dict."""
    errors: list[str] = []

    # 1. Duplicate station codes or train numbers
    dup_stations = stations_df[stations_df.duplicated(subset=["code"], keep=False)]["code"].tolist()
    if dup_stations:
        errors.append(f"Duplicate station codes: {sorted(set(dup_stations))}")

    dup_trains = trains_df[trains_df.duplicated(subset=["number"], keep=False)]["number"].tolist()
    if dup_trains:
        errors.append(f"Duplicate train numbers: {sorted(set(dup_trains))}")

    # 2. India lat/lon bounding box
    has_latitude = stations_df["latitude"].notna()
    has_longitude = stations_df["longitude"].notna()
    partial_geo = stations_df[has_latitude != has_longitude]
    for _, row in partial_geo.iterrows():
        errors.append(f"Station {row['code']} must have both coordinates or neither")

    has_coordinates = has_latitude & has_longitude
    bad_geo = stations_df[
        has_coordinates
        & (
            (stations_df["latitude"] < INDIA_LAT_MIN)
            | (stations_df["latitude"] > INDIA_LAT_MAX)
            | (stations_df["longitude"] < INDIA_LON_MIN)
            | (stations_df["longitude"] > INDIA_LON_MAX)
        )
    ]
    for _, row in bad_geo.iterrows():
        errors.append(
            f"Station {row['code']} coordinates ({row['latitude']}, {row['longitude']}) "
            "outside India bounding box"
        )

    known_stations = set(stations_df["code"].astype(str))
    known_trains = set(trains_df["number"].astype(str))

    # 3. Unknown stations or trains in schedules
    unknown_stop_trains = set(schedules_df["train_number"].astype(str)) - known_trains
    if unknown_stop_trains:
        errors.append(f"Schedule references unknown trains: {sorted(unknown_stop_trains)}")

    unknown_stop_stations = set(schedules_df["station_code"].astype(str)) - known_stations
    if unknown_stop_stations:
        errors.append(f"Schedule references unknown stations: {sorted(unknown_stop_stations)}")

    # 4. Per-train route checks
    trains_by_num = (
        trains_df.drop_duplicates(subset=["number"], keep="first")
        .set_index("number")
        .to_dict(orient="index")
    )
    for train_no, group in schedules_df.groupby("train_number", sort=False):
        g = group.reset_index(drop=True)
        seqs = g["stop_sequence"].tolist()
        if seqs != sorted(seqs) or len(seqs) != len(set(seqs)):
            errors.append(f"Train {train_no}: non-monotonic or duplicate stop_sequence {seqs}")

        dists = g["distance_km"].tolist()
        for i in range(1, len(dists)):
            if dists[i] < dists[i - 1]:
                errors.append(
                    f"Train {train_no}: distance_km decreased from {dists[i - 1]} to {dists[i]}"
                )

        # First/last stop vs source/destination
        if str(train_no) in trains_by_num:
            t_meta = trains_by_num[str(train_no)]
            first_stn = str(g.iloc[0]["station_code"])
            last_stn = str(g.iloc[-1]["station_code"])
            if first_stn != str(t_meta["source_code"]):
                errors.append(
                    f"Train {train_no}: first stop {first_stn} != source_code {t_meta['source_code']}"
                )
            if last_stn != str(t_meta["destination_code"]):
                errors.append(
                    f"Train {train_no}: last stop {last_stn} != destination_code {t_meta['destination_code']}"
                )

        # Time monotonicity & arrival <= departure within a stop
        prev_abs_min: int | None = None
        for _, row in g.iterrows():
            day = int(row["day_offset"])
            arr_m = _time_to_minutes(row["arrival_time"])
            dep_m = _time_to_minutes(row["departure_time"])
            raw_halt = row.get("halt_minutes") if hasattr(row, "get") else None
            halt_min = int(raw_halt) if raw_halt is not None and not pd.isna(raw_halt) else None
            arr_abs, dep_abs = _resolve_stop_minutes(day, arr_m, dep_m, halt_min, prev_abs_min)

            if arr_abs is not None and dep_abs is not None and dep_abs < arr_abs:
                errors.append(
                    f"Train {train_no} stop {row['station_code']}: "
                    f"departure {row['departure_time']} < arrival {row['arrival_time']}"
                )

            cur_start = arr_abs if arr_abs is not None else dep_abs
            if prev_abs_min is not None and cur_start is not None and cur_start < prev_abs_min:
                errors.append(
                    f"Train {train_no} stop {row['station_code']}: "
                    "time went backwards without day_offset increase"
                )
            prev_abs_min = dep_abs if dep_abs is not None else arr_abs

    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "errors": errors,
        "summary": {
            "stations": len(stations_df),
            "trains": len(trains_df),
            "schedules": len(schedules_df),
        },
    }


def validate_processed(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Load cleaned Parquet files, validate, and write validation_report.json."""
    stations_df = pd.read_parquet(processed_dir / "stations_clean.parquet")
    trains_df = pd.read_parquet(processed_dir / "trains_clean.parquet")
    schedules_df = pd.read_parquet(processed_dir / "schedules_clean.parquet")

    report = validate_dataframes(stations_df, trains_df, schedules_df)
    if not dry_run:
        with (processed_dir / "validation_report.json").open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    if not report["valid"]:
        logger.error("Validation failed with %d errors: %s", report["error_count"], report["errors"])
    else:
        logger.info("Validation passed: %s", report["summary"])
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    report = validate_processed()
    print(f"[03_validate] valid={report['valid']} errors={report['error_count']}")
    if not report["valid"]:
        for err in report["errors"]:
            print(f"  ERROR: {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
