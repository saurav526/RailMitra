"""Step 4: Build a NetworkX route graph from cleaned schedules and save as JSON."""

import json
import logging
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd

logger = logging.getLogger("pipeline.route_graph")

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = REPO_ROOT / "data" / "processed"


def _abs_minutes(time_str: object, day_offset: int) -> int | None:
    if time_str is None or (isinstance(time_str, float) and pd.isna(time_str)):
        return None
    s = str(time_str).strip()
    if not s or s.lower() == "none":
        return None
    hh, mm = s.split(":")
    return day_offset * 1440 + int(hh) * 60 + int(mm)


def _arrival_day_offset(arr_time: object, dep_time: object, day_offset: int) -> int:
    """Return the arrival day_offset, adjusting for overnight halts (dep < arr)."""
    arr_min = _abs_minutes(arr_time, 0)
    dep_min = _abs_minutes(dep_time, 0)
    if arr_min is not None and dep_min is not None and dep_min < arr_min and day_offset > 0:
        return day_offset - 1
    return day_offset


def build_route_graph(
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    dry_run: bool = False,
) -> nx.MultiDiGraph:
    """Build a directed multigraph of consecutive stops per train."""
    stations_df = pd.read_parquet(processed_dir / "stations_clean.parquet")
    trains_df = pd.read_parquet(processed_dir / "trains_clean.parquet")
    schedules_df = pd.read_parquet(processed_dir / "schedules_clean.parquet")

    graph = nx.MultiDiGraph()

    for _, stn in stations_df.iterrows():
        graph.add_node(
            str(stn["code"]),
            name=str(stn["name"]),
            state=str(stn["state"]),
            zone=str(stn["zone"]),
            latitude=None if pd.isna(stn["latitude"]) else float(stn["latitude"]),
            longitude=None if pd.isna(stn["longitude"]) else float(stn["longitude"]),
        )

    trains_meta = trains_df.set_index("number").to_dict(orient="index")

    for train_no, group in schedules_df.groupby("train_number", sort=False):
        t_no = str(train_no)
        meta = trains_meta.get(t_no, {})
        runs_on = str(meta.get("runs_on", "1111111"))
        stops = group.sort_values("stop_sequence").reset_index(drop=True)

        for i in range(len(stops) - 1):
            curr = stops.iloc[i]
            nxt = stops.iloc[i + 1]
            dep_min = _abs_minutes(curr["departure_time"], int(curr["day_offset"]))
            nxt_arr_day = _arrival_day_offset(
                nxt["arrival_time"], nxt["departure_time"], int(nxt["day_offset"])
            )
            arr_min = _abs_minutes(nxt["arrival_time"], nxt_arr_day)
            duration = (arr_min - dep_min) if (dep_min is not None and arr_min is not None) else 0
            distance = float(nxt["distance_km"]) - float(curr["distance_km"])

            graph.add_edge(
                str(curr["station_code"]),
                str(nxt["station_code"]),
                key=f"{t_no}:{int(curr['stop_sequence'])}",
                train_number=t_no,
                runs_on=runs_on,
                from_seq=int(curr["stop_sequence"]),
                to_seq=int(nxt["stop_sequence"]),
                distance_km=round(distance, 2),
                duration_minutes=max(0, duration),
            )

    if not dry_run:
        data = nx.node_link_data(graph)
        with (processed_dir / "route_graph.json").open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        logger.info(
            "Saved route_graph.json (%d nodes, %d edges)",
            graph.number_of_nodes(),
            graph.number_of_edges(),
        )
    return graph


def load_route_graph(graph_path: Path | None = None) -> nx.MultiDiGraph:
    """Load the serialized route graph from disk."""
    path = graph_path or (DEFAULT_PROCESSED_DIR / "route_graph.json")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return nx.node_link_graph(data)


def find_trains_between(
    graph: nx.MultiDiGraph,
    from_code: str,
    to_code: str,
    weekday: int | None = None,
) -> list[dict[str, Any]]:
    """Find direct trains from `from_code` to `to_code` optionally filtered by weekday (0=Mon..6=Sun)."""
    from_code = from_code.upper()
    to_code = to_code.upper()
    if from_code not in graph or to_code not in graph:
        return []

    # Collect per-train ordered edge appearances along the route
    train_from_seq: dict[str, int] = {}
    train_to_seq: dict[str, int] = {}
    train_runs_on: dict[str, str] = {}

    for u, v, attrs in graph.edges(data=True):
        t_no = str(attrs["train_number"])
        runs_on = str(attrs.get("runs_on", "1111111"))
        train_runs_on[t_no] = runs_on
        if u == from_code:
            seq = int(attrs["from_seq"])
            if t_no not in train_from_seq or seq < train_from_seq[t_no]:
                train_from_seq[t_no] = seq
        if v == to_code:
            seq = int(attrs["to_seq"])
            if t_no not in train_to_seq or seq > train_to_seq[t_no]:
                train_to_seq[t_no] = seq

    results: list[dict[str, Any]] = []
    for t_no, f_seq in train_from_seq.items():
        t_seq = train_to_seq.get(t_no)
        if t_seq is None or f_seq >= t_seq:
            continue
        runs_on = train_runs_on[t_no]
        if weekday is not None and (len(runs_on) != 7 or runs_on[weekday] != "1"):
            continue
        results.append(
            {
                "train_number": t_no,
                "from_seq": f_seq,
                "to_seq": t_seq,
                "runs_on": runs_on,
            }
        )
    return sorted(results, key=lambda r: r["train_number"])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    g = build_route_graph()
    print(f"[04_build_route_graph] nodes={g.number_of_nodes()} edges={g.number_of_edges()}")


if __name__ == "__main__":
    main()
