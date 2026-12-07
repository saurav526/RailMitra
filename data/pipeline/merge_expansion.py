"""Merge and deduplicate data/raw/expansion/*.csv into base data/raw/ CSVs.

Preserves every existing row in data/raw/stations.csv, trains.csv, and
schedules.csv, validates foreign-key references before appending, and
optionally creates one atomic git commit per updated CSV.

Usage:
    python data/pipeline/merge_expansion.py --dry-run
    python data/pipeline/merge_expansion.py --validate
    python data/pipeline/merge_expansion.py --commit --validate
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"
EXPANSION_DIR = RAW_DIR / "expansion"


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
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in fieldnames})


def git_commit_file(rel_path: str, message: str) -> None:
    subprocess.run(["git", "add", rel_path], cwd=REPO_ROOT, check=True)
    subprocess.run(["git", "commit", "-m", message], cwd=REPO_ROOT, check=True)
    print(f"Committed: {message}")


def run_validation_pipeline() -> None:
    for script_name in ("01_ingest.py", "02_clean.py", "03_validate.py"):
        script_path = REPO_ROOT / "data" / "pipeline" / script_name
        if not script_path.exists():
            raise FileNotFoundError(f"Missing pipeline script: {script_path}")
        print(f"Running data/pipeline/{script_name}...")
        subprocess.run([sys.executable, str(script_path)], cwd=REPO_ROOT, check=True)


def merge_stations(dry_run: bool, commit: bool) -> set[str]:
    base_path = RAW_DIR / "stations.csv"
    fieldnames, existing = read_csv_rows(base_path)
    known_codes = {r["code"].strip().upper() for r in existing if r.get("code")}

    new_rows: list[dict[str, str]] = []
    skipped_dupes = 0

    for exp_file in sorted(EXPANSION_DIR.glob("stations_*.csv")):
        _, rows = read_csv_rows(exp_file)
        for row in rows:
            code = (row.get("code") or "").strip().upper()
            if not code or code in known_codes:
                skipped_dupes += 1
                continue
            row["code"] = code
            known_codes.add(code)
            new_rows.append(row)

    print(
        f"[stations.csv] existing={len(existing)}, added={len(new_rows)}, "
        f"skipped_duplicates={skipped_dupes}"
    )
    if not dry_run and new_rows:
        append_csv_rows(base_path, fieldnames, new_rows)
        if commit:
            git_commit_file(
                "data/raw/stations.csv",
                f"data(raw): merge {len(new_rows)} deduplicated stations from expansion/",
            )
    return known_codes


def merge_trains(valid_station_codes: set[str], dry_run: bool, commit: bool) -> set[str]:
    base_path = RAW_DIR / "trains.csv"
    fieldnames, existing = read_csv_rows(base_path)
    known_numbers = {r["number"].strip() for r in existing if r.get("number")}

    new_rows: list[dict[str, str]] = []
    skipped_dupes = 0
    skipped_fk = 0

    for exp_file in sorted(EXPANSION_DIR.glob("trains_*.csv")):
        _, rows = read_csv_rows(exp_file)
        for row in rows:
            num = (row.get("number") or "").strip()
            src = (row.get("source_code") or "").strip().upper()
            dst = (row.get("destination_code") or "").strip().upper()
            if not num or num in known_numbers:
                skipped_dupes += 1
                continue
            if src not in valid_station_codes or dst not in valid_station_codes:
                skipped_fk += 1
                continue
            row["number"] = num
            row["source_code"] = src
            row["destination_code"] = dst
            known_numbers.add(num)
            new_rows.append(row)

    print(
        f"[trains.csv] existing={len(existing)}, added={len(new_rows)}, "
        f"skipped_duplicates={skipped_dupes}, skipped_missing_station={skipped_fk}"
    )
    if not dry_run and new_rows:
        append_csv_rows(base_path, fieldnames, new_rows)
        if commit:
            git_commit_file(
                "data/raw/trains.csv",
                f"data(raw): merge {len(new_rows)} deduplicated trains from expansion/",
            )
    return known_numbers


def merge_schedules(
    valid_station_codes: set[str],
    valid_train_numbers: set[str],
    dry_run: bool,
    commit: bool,
) -> None:
    base_path = RAW_DIR / "schedules.csv"
    fieldnames, existing = read_csv_rows(base_path)
    trains_with_schedule = {
        r["train_number"].strip() for r in existing if r.get("train_number")
    }

    candidate_by_train: dict[str, list[dict[str, str]]] = defaultdict(list)
    for exp_file in sorted(EXPANSION_DIR.glob("schedules_*.csv")):
        _, rows = read_csv_rows(exp_file)
        for row in rows:
            tnum = (row.get("train_number") or "").strip()
            if tnum:
                row["train_number"] = tnum
                row["station_code"] = (row.get("station_code") or "").strip().upper()
                candidate_by_train[tnum].append(row)

    new_rows: list[dict[str, str]] = []
    skipped_existing_trains = 0
    skipped_invalid_trains = 0

    for tnum, stops in candidate_by_train.items():
        if tnum in trains_with_schedule:
            skipped_existing_trains += 1
            continue
        if tnum not in valid_train_numbers:
            skipped_invalid_trains += 1
            continue
        if any(s["station_code"] not in valid_station_codes for s in stops):
            skipped_invalid_trains += 1
            continue

        stops.sort(key=lambda r: int(r["stop_sequence"]))
        trains_with_schedule.add(tnum)
        new_rows.extend(stops)

    print(
        f"[schedules.csv] existing={len(existing)}, added={len(new_rows)}, "
        f"skipped_existing_trains={skipped_existing_trains}, "
        f"skipped_invalid_fk_trains={skipped_invalid_trains}"
    )
    if not dry_run and new_rows:
        append_csv_rows(base_path, fieldnames, new_rows)
        if commit:
            git_commit_file(
                "data/raw/schedules.csv",
                f"data(raw): merge {len(new_rows)} deduplicated schedule stops from expansion/",
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deduplicate and merge data/raw/expansion/*.csv into base data/raw/ CSVs."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview merge counts without modifying any CSV files.",
    )
    parser.add_argument(
        "--commit",
        action="store_true",
        help="Create one git commit per updated CSV file (stations, trains, schedules).",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run 01_ingest.py, 02_clean.py, and 03_validate.py after merging.",
    )
    args = parser.parse_args()

    if not EXPANSION_DIR.exists():
        raise FileNotFoundError(f"Expansion directory not found: {EXPANSION_DIR}")

    valid_stations = merge_stations(dry_run=args.dry_run, commit=args.commit)
    valid_trains = merge_trains(valid_stations, dry_run=args.dry_run, commit=args.commit)
    merge_schedules(valid_stations, valid_trains, dry_run=args.dry_run, commit=args.commit)

    if args.validate and not args.dry_run:
        run_validation_pipeline()


if __name__ == "__main__":
    main()
