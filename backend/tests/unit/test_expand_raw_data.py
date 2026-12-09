import csv
import importlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PIPELINE_DIR = REPO_ROOT / "data" / "pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

expand_mod = importlib.import_module("expand_raw_data")


def test_add_trains_skips_non_numeric_train_ids(tmp_path: Path, monkeypatch) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / "stations.csv").write_text("code\nAAA\nBBB\n", encoding="utf-8")
    (raw_dir / "trains.csv").write_text(
        "number,name,name_hi,type,source_code,destination_code,runs_on,"
        "classes_available,avg_speed_kmph\n",
        encoding="utf-8",
    )
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    with (source_dir / "trains.json").open("w", encoding="utf-8") as f:
        json.dump(
            {
                "features": [
                    {
                        "properties": {
                            "number": "11039-Slip",
                            "name": "Coach slip",
                            "from_station_code": "AAA",
                            "to_station_code": "BBB",
                        }
                    },
                    {
                        "properties": {
                            "number": "12345",
                            "name": "Valid Express",
                            "from_station_code": "AAA",
                            "to_station_code": "BBB",
                        }
                    },
                ]
            },
            f,
        )
    monkeypatch.setattr(expand_mod, "RAW_DIR", raw_dir)

    expand_mod.add_trains(source_dir, limit=1, no_commit=True)

    with (raw_dir / "trains.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [row["number"] for row in rows] == ["12345"]
