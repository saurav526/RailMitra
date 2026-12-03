"""Orchestrate the 5-stage RailMitra static data pipeline."""

import argparse
import importlib
import logging
import sys
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

step_01 = importlib.import_module("01_ingest")
step_02 = importlib.import_module("02_clean")
step_03 = importlib.import_module("03_validate")
step_04 = importlib.import_module("04_build_route_graph")
step_05 = importlib.import_module("05_load_to_db")


def run_pipeline(from_step: int = 1, only: int | None = None, dry_run: bool = False) -> None:
    """Run pipeline steps 1..5 with optional filtering and dry-run mode."""
    steps_to_run = [only] if only is not None else list(range(from_step, 6))

    for step in steps_to_run:
        if step == 1:
            res = step_01.ingest_raw_data()
            print(f"[Step 1 - Ingest] {res['counts']}")
        elif step == 2:
            counts = step_02.clean_data(dry_run=dry_run)
            print(f"[Step 2 - Clean] {counts}")
        elif step == 3:
            report = step_03.validate_processed(dry_run=dry_run)
            print(f"[Step 3 - Validate] valid={report['valid']} errors={report['error_count']}")
            if not report["valid"]:
                for err in report["errors"]:
                    print(f"  ERROR: {err}", file=sys.stderr)
                sys.exit(1)
        elif step == 4:
            graph = step_04.build_route_graph(dry_run=dry_run)
            print(
                f"[Step 4 - Route Graph] nodes={graph.number_of_nodes()} "
                f"edges={graph.number_of_edges()}"
            )
        elif step == 5:
            summary = step_05.load_to_db(dry_run=dry_run)
            print(f"[Step 5 - Load DB] {summary}")
        else:
            raise ValueError(f"Unknown pipeline step: {step}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RailMitra static data pipeline.")
    parser.add_argument("--from-step", type=int, default=1, help="Start from step 1..5")
    parser.add_argument("--only", type=int, default=None, help="Run only a single step 1..5")
    parser.add_argument("--dry-run", action="store_true", help="Do not write output files or DB")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    run_pipeline(from_step=args.from_step, only=args.only, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
