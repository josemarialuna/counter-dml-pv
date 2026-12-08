from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from .config import load_config
from .inputs import load_and_regularize_dataset, summarize_coverage


ANALYSIS_METHODS = ("comparison", "counterfactual", "rdtools")


def ensure_output_dirs(output_dir: Path) -> dict[str, Path]:
    figures = output_dir / "figures"
    per_dataset = output_dir / "per_dataset"
    output_dir.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    per_dataset.mkdir(parents=True, exist_ok=True)
    return {"root": output_dir, "figures": figures, "per_dataset": per_dataset}


def build_comparison_table(
    counterfactual_summary: pd.DataFrame, rdtools_summary: pd.DataFrame
) -> pd.DataFrame:
    valid_rdtools = rdtools_summary[rdtools_summary["status"] == "ok"].copy()
    merged = counterfactual_summary.merge(
        valid_rdtools,
        on=["dataset_id", "dataset_name"],
        how="left",
    )
    merged["absolute_delta_pct_per_year"] = (
        merged["loss_rate_pct_per_year"] - merged["rd_pct_per_year"]
    ).abs()
    return merged


def run_pipeline(
    config_path: Path, output_dir: Path, *, method: str = "comparison"
) -> dict[str, pd.DataFrame]:
    if method not in ANALYSIS_METHODS:
        raise ValueError(f"Unknown analysis method: {method}")
    include_counterfactual = method in ("comparison", "counterfactual")
    include_rdtools = method in ("comparison", "rdtools")

    if include_counterfactual:
        from . import counterfactual
    if include_rdtools:
        import pvlib
        import rdtools

        from . import rdtools_analysis

    analysis, datasets = load_config(config_path)
    output_dirs = ensure_output_dirs(output_dir)

    coverage_frames: list[pd.DataFrame] = []
    daily_frames: list[pd.DataFrame] = []
    counterfactual_prediction_frames: list[pd.DataFrame] = []
    counterfactual_summary_rows: list[dict[str, Any]] = []
    rdtools_summary_rows: list[dict[str, Any]] = []

    for dataset in datasets:
        regular = load_and_regularize_dataset(dataset, analysis)
        coverage_frames.append(summarize_coverage(dataset, regular, analysis))

        if include_counterfactual:
            daily = counterfactual.aggregate_daily_counterfactual(dataset, regular, analysis)
            daily_frames.append(daily.reset_index().rename(columns={"index": "date"}))
            annual_predictions, envelope, cf_summary = counterfactual.run_counterfactual_analysis(
                dataset, daily, analysis, output_dirs["figures"]
            )
            counterfactual_prediction_frames.append(annual_predictions)
            counterfactual_summary_rows.append(cf_summary)
            envelope.to_csv(
                output_dirs["per_dataset"] / f"{dataset.id}_counterfactual_envelope.csv",
                index=False,
            )

        if include_rdtools:
            for case in analysis.rdtools_cases:
                rdtools_summary_rows.append(
                    rdtools_analysis.run_rdtools_analysis(
                        dataset, regular, analysis, case, output_dirs["figures"]
                    )
                )

    results = {"coverage_summary": pd.concat(coverage_frames, ignore_index=True)}
    if include_counterfactual:
        results["counterfactual_daily_summary"] = pd.concat(daily_frames, ignore_index=True)
        results["counterfactual_annual_predictions"] = pd.concat(
            counterfactual_prediction_frames, ignore_index=True
        )
        results["counterfactual_summary"] = pd.DataFrame(counterfactual_summary_rows)
    if include_rdtools:
        results["rdtools_summary"] = pd.DataFrame(rdtools_summary_rows)
    if method == "comparison":
        results["comparison_summary"] = build_comparison_table(
            results["counterfactual_summary"], results["rdtools_summary"]
        )

    for name, result in results.items():
        result.to_csv(output_dirs["root"] / f"{name}.csv", index=False)

    run_metadata: dict[str, Any] = {
        "config_path": str(config_path),
        "output_dir": str(output_dir),
    }
    if include_rdtools:
        run_metadata["rdtools_version"] = getattr(rdtools, "__version__", "unknown")
        run_metadata["pvlib_version"] = getattr(pvlib, "__version__", "unknown")
    run_metadata["datasets"] = [dataset.id for dataset in datasets]
    if method != "comparison":
        run_metadata["method"] = method
    with (output_dirs["root"] / "run_metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(run_metadata, handle, indent=2)

    return results
