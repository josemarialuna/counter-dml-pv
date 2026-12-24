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

from soco_pv.comparison import ANALYSIS_METHODS, run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the counterfactual analysis, RdTools, or their comparison."
    )
    parser.add_argument(
        "--method",
        choices=ANALYSIS_METHODS,
        default="comparison",
        help="Analysis to run. The default runs the counterfactual and RdTools together.",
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
        help="Output directory. Defaults to outputs/ for comparison or a method-specific directory.",
    )
    return parser.parse_args()


def main() -> None:
    warnings.filterwarnings("ignore", category=Pandas4Warning)
    args = parse_args()
    output_dir = args.output_dir
    if output_dir is None:
        if args.method == "comparison":
            output_dir = ROOT / "outputs"
        else:
            output_dir = ROOT / "revision_igpl" / "resultados" / args.method
    results = run_pipeline(args.config, output_dir, method=args.method)
    summary = results[f"{args.method}_summary"]
    row_label = "Comparison" if args.method == "comparison" else "Summary"
    print("Pipeline completed.")
    print(f"Datasets processed: {summary['dataset_id'].nunique()}")
    print(f"{row_label} rows: {len(summary)}")
    print(f"Outputs written to: {output_dir}")


if __name__ == "__main__":
    main()

