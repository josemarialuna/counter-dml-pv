from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

RD_REQUIRED_COLUMNS = {
    "dataset_id",
    "dataset_name",
    "rdtools_case",
    "status",
    "selected_years",
    "rd_pct_per_year",
}

DML_REQUIRED_COLUMNS = {
    "system",
    "plr_pct",
}

SYSTEM_METADATA_REQUIRED_COLUMNS = {
    "system",
    "file_name",
    "dataset_group",
}

QC_REQUIRED_COLUMNS = {
    "system",
    "final_valid_years_json",
}

OUTPUT_COLUMNS = [
    "dataset_id",
    "approach",
    "experiment_name",
    "rdtools_case",
    "analysis_years",
    "estimated_plr_pct_per_year",
    "estimate_source_column",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Build a single CSV that summarizes the available rdtools and "
            "Double ML PLR experimentation."
        )
    )
    parser.add_argument(
        "--rdtools-root",
        type=Path,
        default=ROOT / "outputs",
        help="Directory to search recursively for rdtools_summary.csv files.",
    )
    parser.add_argument(
        "--double-ml-dir",
        type=Path,
        default=ROOT / "double_ml",
        help="Directory containing the Double ML result files.",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=ROOT / "config",
        help="Directory with dataset config JSON files used to recover display names.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "rdtools_double_ml_experiment_summary.csv",
        help="Destination CSV path.",
    )
    return parser.parse_args()


def ensure_columns(frame: pd.DataFrame, required: set[str], label: str) -> None:
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"{label} is missing required columns: {', '.join(missing)}")


def to_repo_relative(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return str(resolved)


def load_display_name_lookup(config_dir: Path) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for config_path in sorted(config_dir.glob("*.json")):
        with config_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        for dataset in payload.get("datasets", []):
            dataset_id = dataset.get("id")
            display_name = dataset.get("display_name")
            if dataset_id and display_name and dataset_id not in lookup:
                lookup[dataset_id] = display_name
    return lookup


def discover_rdtools_experiment_name(summary_path: Path) -> str:
    metadata_path = summary_path.parent / "run_metadata.json"
    if metadata_path.exists():
        with metadata_path.open("r", encoding="utf-8") as handle:
            metadata = json.load(handle)
        config_path = metadata.get("config_path")
        if config_path:
            return Path(config_path).stem
    if summary_path.parent == ROOT / "outputs":
        return "rdtools"
    return summary_path.parent.name


def load_rdtools_summary(rdtools_root: Path) -> pd.DataFrame:
    summary_paths = sorted(rdtools_root.rglob("rdtools_summary.csv"))
    if not summary_paths:
        raise FileNotFoundError(
            f"No rdtools_summary.csv files were found under {rdtools_root}"
        )

    frames: list[pd.DataFrame] = []
    for summary_path in summary_paths:
        frame = pd.read_csv(summary_path)
        ensure_columns(frame, RD_REQUIRED_COLUMNS, to_repo_relative(summary_path))

        prepared = frame.copy()
        prepared["dataset_group"] = pd.NA
        prepared["system"] = pd.NA
        prepared["approach"] = "rdtools"
        prepared["experiment_name"] = discover_rdtools_experiment_name(summary_path)
        prepared["valid_years_doubleML"] = pd.NA
        prepared["selected_years_rdtools"] = prepared["selected_years"]
        prepared["analysis_years"] = prepared["selected_years_rdtools"]
        prepared["estimated_plr_pct_per_year"] = pd.to_numeric(
            prepared["rd_pct_per_year"], errors="coerce"
        )
        prepared["estimate_source_column"] = "rd_pct_per_year"
        prepared["estimate_source_file"] = to_repo_relative(summary_path)
        prepared["years_source_column"] = "selected_years"
        prepared["years_source_file"] = to_repo_relative(summary_path)
        frames.append(prepared[OUTPUT_COLUMNS])

    return pd.concat(frames, ignore_index=True)


def load_double_ml_summary(
    double_ml_dir: Path, display_name_lookup: dict[str, str]
) -> pd.DataFrame:
    dml_results_path = double_ml_dir / "dml_results.csv"
    system_metadata_path = double_ml_dir / "system_metadata.csv"
    qc_audit_path = double_ml_dir / "qc_audit.csv"

    dml_results = pd.read_csv(dml_results_path)
    system_metadata = pd.read_csv(system_metadata_path)
    qc_audit = pd.read_csv(qc_audit_path)

    ensure_columns(dml_results, DML_REQUIRED_COLUMNS, to_repo_relative(dml_results_path))
    ensure_columns(
        system_metadata,
        SYSTEM_METADATA_REQUIRED_COLUMNS,
        to_repo_relative(system_metadata_path),
    )
    ensure_columns(qc_audit, QC_REQUIRED_COLUMNS, to_repo_relative(qc_audit_path))

    years_lookup = qc_audit[["system", "final_valid_years_json"]].rename(
        columns={"final_valid_years_json": "valid_years_doubleML"}
    )
    metadata_lookup = system_metadata[["system", "file_name", "dataset_group"]]

    merged = dml_results.merge(metadata_lookup, on="system", how="left", validate="one_to_one")
    merged = merged.merge(years_lookup, on="system", how="left", validate="one_to_one")

    merged["dataset_id"] = merged["file_name"].map(
        lambda value: Path(value).stem if pd.notna(value) else pd.NA
    )
    merged["dataset_name"] = merged["dataset_id"].map(display_name_lookup).fillna(
        merged["dataset_id"]
    )
    merged["approach"] = "double_ml"
    merged["experiment_name"] = "double_ml_baseline"
    merged["rdtools_case"] = pd.NA
    merged["status"] = "ok"
    merged["selected_years_rdtools"] = pd.NA
    merged["analysis_years"] = merged["valid_years_doubleML"]
    merged["estimated_plr_pct_per_year"] = pd.to_numeric(
        merged["plr_pct"], errors="coerce"
    )
    merged["estimate_source_column"] = "plr_pct"
    merged["estimate_source_file"] = to_repo_relative(dml_results_path)
    merged["years_source_column"] = "final_valid_years_json"
    merged["years_source_file"] = to_repo_relative(qc_audit_path)

    return merged[OUTPUT_COLUMNS]


def build_summary(
    rdtools_root: Path, double_ml_dir: Path, config_dir: Path
) -> pd.DataFrame:
    display_name_lookup = load_display_name_lookup(config_dir)
    double_ml = load_double_ml_summary(double_ml_dir, display_name_lookup)
    rdtools = load_rdtools_summary(rdtools_root)
    combined = pd.concat([rdtools, double_ml], ignore_index=True)
    return combined.sort_values(
        by=["dataset_id", "approach", "experiment_name", "rdtools_case"],
        na_position="last",
    ).reset_index(drop=True)


def main() -> None:
    args = parse_args()
    summary = build_summary(args.rdtools_root, args.double_ml_dir, args.config_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(args.output, index=False)

    counts = summary["approach"].value_counts(dropna=False).to_dict()
    print(f"Wrote {len(summary)} rows to {args.output}")
    print(f"Rows by approach: {counts}")
    print(f"Unique datasets: {summary['dataset_id'].nunique(dropna=True)}")


if __name__ == "__main__":
    main()

