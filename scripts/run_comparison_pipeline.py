from __future__ import annotations

import argparse
from pathlib import Path
import sys
import warnings

from pandas.errors import Pandas4Warning

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco2025_rdatools.pipeline import run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the DKASC counterfactual vs rdtools comparison pipeline."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config" / "datasets.json",
        help="Path to the JSON config file.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "outputs",
        help="Directory where outputs will be written.",
    )
    return parser.parse_args()


def main() -> None:
    warnings.filterwarnings("ignore", category=Pandas4Warning)
    args = parse_args()
    results = run_pipeline(args.config, args.output_dir)
    comparison = results["comparison_summary"]
    print("Pipeline completed.")
    print(f"Datasets processed: {comparison['dataset_id'].nunique()}")
    print(f"Comparison rows: {len(comparison)}")
    print(f"Outputs written to: {args.output_dir}")


if __name__ == "__main__":
    main()
