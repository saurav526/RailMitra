"""Data validation tests ensuring corrupted fixtures fail loudly."""

import importlib
import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

validate_mod = importlib.import_module("03_validate")


def _base_valid_frames() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    stations = pd.DataFrame(
        [
            {
                "code": "CSMT",
                "name": "Mumbai CSMT",
                "state": "Maharashtra",
                "zone": "CR",
                "latitude": 18.9398,
                "longitude": 72.8355,
                "is_junction": True,
            },
            {
                "code": "PUNE",
                "name": "Pune Junction",
                "state": "Maharashtra",
                "zone": "CR",
                "latitude": 18.5289,
                "longitude": 73.8744,
                "is_junction": True,
            },
        ]
    )
    trains = pd.DataFrame(
        [
            {
                "number": "12123",
                "name": "Deccan Queen",
                "type": "Superfast",
                "source_code": "CSMT",
                "destination_code": "PUNE",
                "runs_on": "1111111",
                "classes_available": "CC|2S",
                "avg_speed_kmph": 61.0,
            }
        ]
    )
    schedules = pd.DataFrame(
        [
            {
                "train_number": "12123",
                "stop_sequence": 1,
                "station_code": "CSMT",
                "arrival_time": None,
                "departure_time": "17:10",
                "day_offset": 0,
                "distance_km": 0.0,
                "halt_minutes": 0,
                "default_platform": "7",
            },
            {
                "train_number": "12123",
                "stop_sequence": 2,
                "station_code": "PUNE",
                "arrival_time": "20:25",
                "departure_time": None,
                "day_offset": 0,
                "distance_km": 192.0,
                "halt_minutes": 0,
                "default_platform": "1",
            },
        ]
    )
    return stations, trains, schedules


def test_valid_fixture_passes() -> None:
    stations, trains, schedules = _base_valid_frames()
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is True
    assert report["error_count"] == 0


def test_catches_unknown_station_code() -> None:
    stations, trains, schedules = _base_valid_frames()
    schedules.loc[1, "station_code"] = "NOPE"
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is False
    assert any("unknown stations" in e.lower() for e in report["errors"])


def test_catches_backwards_time_without_day_offset() -> None:
    stations, trains, schedules = _base_valid_frames()
    schedules.loc[1, "arrival_time"] = "16:00"
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is False
    assert any("backwards" in e.lower() for e in report["errors"])


def test_catches_duplicate_train_number() -> None:
    stations, trains, schedules = _base_valid_frames()
    trains = pd.concat([trains, trains.iloc[[0]]], ignore_index=True)
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is False
    assert any("duplicate train" in e.lower() for e in report["errors"])


def test_catches_lat_lon_outside_india() -> None:
    stations, trains, schedules = _base_valid_frames()
    stations.loc[0, "latitude"] = 51.5074  # London
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is False
    assert any("bounding box" in e.lower() for e in report["errors"])


def test_allows_both_station_coordinates_to_be_missing() -> None:
    stations, trains, schedules = _base_valid_frames()
    stations.loc[0, ["latitude", "longitude"]] = [float("nan"), float("nan")]

    report = validate_mod.validate_dataframes(stations, trains, schedules)

    assert report["valid"] is True
    assert report["error_count"] == 0


def test_rejects_station_with_only_one_coordinate() -> None:
    stations, trains, schedules = _base_valid_frames()
    stations.loc[0, "latitude"] = float("nan")

    report = validate_mod.validate_dataframes(stations, trains, schedules)

    assert report["valid"] is False
    assert any("both coordinates or neither" in error for error in report["errors"])


def test_allows_valid_overnight_halt() -> None:
    stations, trains, _ = _base_valid_frames()
    stations = pd.concat(
        [
            stations,
            pd.DataFrame(
                [
                    {
                        "code": "KOP",
                        "name": "Kolhapur",
                        "state": "Maharashtra",
                        "zone": "CR",
                        "latitude": 16.705,
                        "longitude": 74.2433,
                        "is_junction": False,
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    trains.loc[0, "destination_code"] = "KOP"
    schedules = pd.DataFrame(
        [
            {
                "train_number": "12123",
                "stop_sequence": 1,
                "station_code": "CSMT",
                "arrival_time": None,
                "departure_time": "20:20",
                "day_offset": 0,
                "distance_km": 0.0,
                "halt_minutes": 0,
                "default_platform": "12",
            },
            {
                "train_number": "12123",
                "stop_sequence": 2,
                "station_code": "PUNE",
                "arrival_time": "23:55",
                "departure_time": "00:05",
                "day_offset": 1,
                "distance_km": 192.0,
                "halt_minutes": 10,
                "default_platform": "1",
            },
            {
                "train_number": "12123",
                "stop_sequence": 3,
                "station_code": "KOP",
                "arrival_time": "07:20",
                "departure_time": None,
                "day_offset": 1,
                "distance_km": 518.0,
                "halt_minutes": 0,
                "default_platform": "1",
            },
        ]
    )
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is True
    assert report["error_count"] == 0


def test_catches_invalid_departure_before_arrival_within_stop() -> None:
    stations, trains, _ = _base_valid_frames()
    stations = pd.concat(
        [
            stations,
            pd.DataFrame(
                [
                    {
                        "code": "KOP",
                        "name": "Kolhapur",
                        "state": "Maharashtra",
                        "zone": "CR",
                        "latitude": 16.705,
                        "longitude": 74.2433,
                        "is_junction": False,
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    trains.loc[0, "destination_code"] = "KOP"
    schedules = pd.DataFrame(
        [
            {
                "train_number": "12123",
                "stop_sequence": 1,
                "station_code": "CSMT",
                "arrival_time": None,
                "departure_time": "10:00",
                "day_offset": 0,
                "distance_km": 0.0,
                "halt_minutes": 0,
                "default_platform": "1",
            },
            {
                "train_number": "12123",
                "stop_sequence": 2,
                "station_code": "PUNE",
                "arrival_time": "14:00",
                "departure_time": "12:00",
                "day_offset": 0,
                "distance_km": 192.0,
                "halt_minutes": 5,
                "default_platform": "1",
            },
            {
                "train_number": "12123",
                "stop_sequence": 3,
                "station_code": "KOP",
                "arrival_time": "20:00",
                "departure_time": None,
                "day_offset": 0,
                "distance_km": 518.0,
                "halt_minutes": 0,
                "default_platform": "1",
            },
        ]
    )
    report = validate_mod.validate_dataframes(stations, trains, schedules)
    assert report["valid"] is False
    assert any("departure 12:00 < arrival 14:00" in e for e in report["errors"])
