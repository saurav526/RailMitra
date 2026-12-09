"""Stepped Indian Railways raw dataset expander for RailMitra.

Merges real Indian Railways data (DataMeet railways JSON format: stations.json,
trains.json, schedules.json) into data/raw/ without deleting or modifying any
existing rows, and commits one step at a time:

    git clone --depth 1 https://github.com/datameet/railways.git /tmp/datameet-railways
    python data/pipeline/expand_raw_data.py --step 1 --source-dir /tmp/datameet-railways
    python data/pipeline/expand_raw_data.py --step 2 --source-dir /tmp/datameet-railways
    python data/pipeline/expand_raw_data.py --step 3 --source-dir /tmp/datameet-railways
    python data/pipeline/expand_raw_data.py --step 4 --source-dir /tmp/datameet-railways
    python data/pipeline/expand_raw_data.py --step 5 --source-dir /tmp/datameet-railways
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
DEFAULT_SOURCE_DIR = Path(tempfile.gettempdir()) / "datameet-railways"


def load_json(source_dir: Path, filename: str):
    """Load a DataMeet railways JSON file from the local source directory."""
    path = source_dir / filename
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Clone the DataMeet railways repository locally "
            f"(e.g. to {source_dir}) and pass --source-dir."
        )
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"Missing CSV header in {path}")
        return list(reader.fieldnames), list(reader)


def append_csv_rows(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    if not rows:
        return
    needs_newline = False
    if path.exists() and path.stat().st_size > 0:
        with path.open("rb") as f:
            f.seek(-1, 2)
            needs_newline = f.read(1) != b"\n"

    with path.open("a", encoding="utf-8", newline="") as f:
        if needs_newline:
            f.write("\n")
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writerows(rows)


def git_commit(rel_path: str, message: str, no_commit: bool = False) -> None:
    if no_commit:
        print(f"[--no-commit] Skipping git commit for {rel_path}: {message}")
        return
    subprocess.run(["git", "add", rel_path], cwd=REPO_ROOT, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=REPO_ROOT, check=True)
    print(f"Committed: {message}")


def validate_pipeline() -> None:
    validator = REPO_ROOT / "data" / "pipeline" / "03_validate.py"
    if validator.exists():
        print("Running data/pipeline/03_validate.py...")
        subprocess.run([sys.executable, str(validator)], cwd=REPO_ROOT, check=True)
    else:
        print("Validation script not found; skipping automated validation.")


def _normalize_time(value: str | None) -> str:
    raw = (value or "").strip()
    if not raw or raw.lower() == "none":
        return ""
    return raw[:5]


def add_stations_batch(source_dir: Path, batch_num: int, limit: int, no_commit: bool) -> None:
    stations_path = RAW_DIR / "stations.csv"
    fieldnames, existing = read_csv_rows(stations_path)
    existing_codes = {r["code"].strip().upper() for r in existing}

    stations_geo = load_json(source_dir, "stations.json")
    new_rows: list[dict[str, str]] = []

    for feat in stations_geo.get("features", []):
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        code = (props.get("code") or "").strip().upper()
        name = (props.get("name") or "").strip()

        if not code or not name or code in existing_codes:
            continue
        lon = coords[0] if len(coords) > 0 else None
        lat = coords[1] if len(coords) > 1 else None

        existing_codes.add(code)
        is_jn = "JN" in name.upper() or "JUNCTION" in name.upper()
        new_rows.append(
            {
                "code": code,
                "name": name,
                "name_hi": name,
                "name_mr": name,
                "state": (props.get("state") or "Unknown").strip(),
                "zone": (props.get("zone") or "IR").strip(),
                "latitude": f"{float(lat):.4f}" if lat is not None else "",
                "longitude": f"{float(lon):.4f}" if lon is not None else "",
                "is_junction": "true" if is_jn else "false",
            }
        )
        if len(new_rows) >= limit:
            break

    append_csv_rows(stations_path, fieldnames, new_rows)
    print(f"Appended {len(new_rows)} real stations to data/raw/stations.csv.")
    git_commit(
        "data/raw/stations.csv",
        f"data(raw): add {len(new_rows)} real Indian Railways stations (batch {batch_num})",
        no_commit=no_commit,
    )


def add_trains(source_dir: Path, limit: int, no_commit: bool) -> None:
    _, existing_stations = read_csv_rows(RAW_DIR / "stations.csv")
    valid_station_codes = {r["code"].strip().upper() for r in existing_stations}

    trains_path = RAW_DIR / "trains.csv"
    fieldnames, existing_trains = read_csv_rows(trains_path)
    existing_train_nums = {r["number"].strip() for r in existing_trains}

    trains_geo = load_json(source_dir, "trains.json")
    new_rows: list[dict[str, str]] = []

    for feat in trains_geo.get("features", []):
        props = feat.get("properties") or {}
        num = str(props.get("number") or "").strip()
        name = (props.get("name") or "").strip()
        src = (props.get("from_station_code") or "").strip().upper()
        dst = (props.get("to_station_code") or "").strip().upper()

        if not num.isdigit() or not name or num in existing_train_nums:
            continue
        if src not in valid_station_codes or dst not in valid_station_codes:
            continue

        dist = float(props.get("distance") or 0)
        dur_h = float(props.get("duration_h") or 0) + float(props.get("duration_m") or 0) / 60.0
        avg_speed = round(dist / dur_h, 1) if dur_h > 0 and dist > 0 else 55.0

        classes = [
            code
            for flag, code in [
                ("first_ac", "1A"),
                ("second_ac", "2A"),
                ("third_ac", "3A"),
                ("sleeper", "SL"),
                ("chair_car", "CC"),
                ("first_class", "FC"),
            ]
            if props.get(flag)
        ]

        existing_train_nums.add(num)
        new_rows.append(
            {
                "number": num,
                "name": name,
                "name_hi": name,
                "type": (props.get("type") or "Express").strip(),
                "source_code": src,
                "destination_code": dst,
                "runs_on": "1111111",
                "classes_available": "|".join(classes) if classes else "SL|3A",
                "avg_speed_kmph": f"{avg_speed:.1f}",
            }
        )
        if len(new_rows) >= limit:
            break

    append_csv_rows(trains_path, fieldnames, new_rows)
    print(f"Appended {len(new_rows)} real trains to data/raw/trains.csv.")
    git_commit(
        "data/raw/trains.csv",
        f"data(raw): add {len(new_rows)} real Indian Railways trains",
        no_commit=no_commit,
    )


def add_schedules_batch(source_dir: Path, batch_num: int, min_stops: int, no_commit: bool) -> None:
    _, existing_stations = read_csv_rows(RAW_DIR / "stations.csv")
    _, existing_trains = read_csv_rows(RAW_DIR / "trains.csv")
    valid_station_codes = {r["code"].strip().upper() for r in existing_stations}
    valid_train_nums = {r["number"].strip() for r in existing_trains}

    schedules_path = RAW_DIR / "schedules.csv"
    fieldnames, existing_schedules = read_csv_rows(schedules_path)
    existing_trains_with_sched = {r["train_number"].strip() for r in existing_schedules}

    schedules_raw = load_json(source_dir, "schedules.json")
    stops_by_train: dict[str, list[dict]] = {}
    for row in schedules_raw:
        tnum = str(row.get("train_number") or "").strip()
        scode = (row.get("station_code") or "").strip().upper()
        if (
            tnum in valid_train_nums
            and tnum not in existing_trains_with_sched
            and scode in valid_station_codes
        ):
            stops_by_train.setdefault(tnum, []).append(row)

    new_rows: list[dict[str, str]] = []
    for tnum, stops in stops_by_train.items():
        if len(stops) < 2:
            continue
        for seq, stop in enumerate(stops, start=1):
            arr = _normalize_time(stop.get("arrival"))
            dep = _normalize_time(stop.get("departure"))
            if seq == 1:
                arr = ""
            if seq == len(stops):
                dep = ""
            day = max(0, int(stop.get("day") or 1) - 1)
            new_rows.append(
                {
                    "train_number": tnum,
                    "stop_sequence": str(seq),
                    "station_code": stop["station_code"].strip().upper(),
                    "arrival_time": arr,
                    "departure_time": dep,
                    "day_offset": str(day),
                    "distance_km": "0.0",
                    "halt_minutes": "2" if arr and dep else "0",
                    "default_platform": "1",
                }
            )
        if len(new_rows) >= min_stops:
            break

    append_csv_rows(schedules_path, fieldnames, new_rows)
    print(f"Appended {len(new_rows)} real schedule stops to data/raw/schedules.csv.")
    git_commit(
        "data/raw/schedules.csv",
        f"data(raw): add {len(new_rows)} real train schedule stops (batch {batch_num})",
        no_commit=no_commit,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Expand data/raw CSVs one commit at a time.")
    parser.add_argument(
        "--step",
        type=int,
        required=True,
        choices=[1, 2, 3, 4, 5],
        help="Step number (1-2: stations, 3: trains, 4-5: schedules + validate).",
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=DEFAULT_SOURCE_DIR,
        help="Directory containing stations.json, trains.json, and schedules.json.",
    )
    parser.add_argument(
        "--no-commit",
        action="store_true",
        help="Update the CSV without creating a git commit.",
    )
    args = parser.parse_args()

    if args.step == 1:
        add_stations_batch(args.source_dir, batch_num=1, limit=550, no_commit=args.no_commit)
    elif args.step == 2:
        add_stations_batch(args.source_dir, batch_num=2, limit=550, no_commit=args.no_commit)
    elif args.step == 3:
        add_trains(args.source_dir, limit=1050, no_commit=args.no_commit)
    elif args.step == 4:
        add_schedules_batch(args.source_dir, batch_num=1, min_stops=750, no_commit=args.no_commit)
    elif args.step == 5:
        add_schedules_batch(args.source_dir, batch_num=2, min_stops=750, no_commit=args.no_commit)
        validate_pipeline()


if __name__ == "__main__":
    main()
