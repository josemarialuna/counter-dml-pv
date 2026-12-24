from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from ..config import AnalysisConfig, DatasetConfig


matplotlib.use("Agg")
import matplotlib.pyplot as plt


def aggregate_daily_counterfactual(
    dataset: DatasetConfig, regular: pd.DataFrame, analysis: AnalysisConfig
) -> pd.DataFrame:
    frame = regular.copy()
    interval_hours = pd.Timedelta(analysis.resample_frequency) / pd.Timedelta(hours=1)
    frame["energy_kwh_interval"] = frame["power_kw"] * interval_hours

    daily = pd.DataFrame(index=frame.resample("D").size().index)
    daily["energy_kwh"] = frame["energy_kwh_interval"].resample("D").sum(min_count=1)
    daily["ghi_mean"] = frame["ghi"].resample("D").mean()
    daily["temp_air_mean_c"] = frame["temp_air_c"].resample("D").mean()
    daily["rainfall_mm"] = frame["daily_rainfall_mm"].resample("D").max()
    daily["power_coverage"] = frame["power_kw"].resample("D").apply(lambda s: s.notna().mean())
    daily["ghi_coverage"] = frame["ghi"].resample("D").apply(lambda s: s.notna().mean())
    daily["temp_coverage"] = frame["temp_air_c"].resample("D").apply(
        lambda s: s.notna().mean()
    )
    daily["year"] = daily.index.year
    daily["rainfall_mm"] = daily["rainfall_mm"].fillna(0)

    valid_years = daily["year"].between(analysis.paper_year_start, analysis.paper_year_end)
    valid_days = (
        (daily["power_coverage"] >= analysis.daily_coverage_threshold)
        & (daily["ghi_coverage"] >= analysis.daily_coverage_threshold)
        & (daily["temp_coverage"] >= analysis.daily_coverage_threshold)
        & (daily["energy_kwh"] > 0)
        & (daily["ghi_mean"] > 0)
    )
    daily = daily.loc[valid_years & valid_days].copy()
    daily["dataset_id"] = dataset.id
    return daily


def _valid_counterfactual_years(daily: pd.DataFrame, analysis: AnalysisConfig) -> list[int]:
    year_counts = daily.groupby("year").size()
    return [
        int(year)
        for year, count in year_counts.items()
        if count >= analysis.min_days_per_year
    ]


def run_counterfactual_analysis(
    dataset: DatasetConfig,
    daily: pd.DataFrame,
    analysis: AnalysisConfig,
    figure_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    valid_years = _valid_counterfactual_years(daily, analysis)
    features = ["ghi_mean", "temp_air_mean_c", "rainfall_mm"]

    annual_observed = (
        daily.groupby("year")["energy_kwh"].sum().rename("observed_energy_kwh").reset_index()
    )

    prediction_rows: list[dict[str, Any]] = []
    for train_year in valid_years:
        train_df = daily[daily["year"] == train_year]
        model = RandomForestRegressor(
            n_estimators=300,
            random_state=42,
            n_jobs=-1,
        )
        model.fit(train_df[features], train_df["energy_kwh"])

        if analysis.counterfactual_eval_mode == "all_other_years":
            eval_years = [year for year in valid_years if year != train_year]
        else:
            eval_years = [year for year in valid_years if year > train_year]

        for eval_year in eval_years:
            eval_df = daily[daily["year"] == eval_year]
            predicted = model.predict(eval_df[features])
            prediction_rows.append(
                {
                    "dataset_id": dataset.id,
                    "train_year": train_year,
                    "eval_year": eval_year,
                    "predicted_energy_kwh": float(np.sum(predicted)),
                    "observed_energy_kwh": float(eval_df["energy_kwh"].sum()),
                    "n_days": int(len(eval_df)),
                }
            )

    annual_predictions = pd.DataFrame(prediction_rows)
    if annual_predictions.empty:
        raise ValueError(f"No counterfactual predictions were generated for {dataset.id}.")

    envelope = (
        annual_predictions.groupby("train_year")["predicted_energy_kwh"]
        .agg(min_predicted_energy_kwh="min", max_predicted_energy_kwh="max", mean_predicted_energy_kwh="mean")
        .reset_index()
    )

    x = envelope["train_year"].to_numpy(dtype=float)
    y = envelope["mean_predicted_energy_kwh"].to_numpy(dtype=float)
    x0 = float(x.min())
    slope, intercept = np.polyfit(x - x0, y, 1)
    baseline_energy = intercept
    loss_rate_pct_per_year = float(100.0 * slope / baseline_energy)

    _plot_counterfactual_envelope(dataset, envelope, slope, intercept, x0, figure_dir)
    _plot_training_bias(dataset, annual_predictions, annual_observed, analysis, figure_dir)

    summary = {
        "dataset_id": dataset.id,
        "dataset_name": dataset.display_name,
        "paper_window_start": analysis.paper_year_start,
        "paper_window_end": analysis.paper_year_end,
        "valid_years": valid_years,
        "loss_rate_pct_per_year": loss_rate_pct_per_year,
        "baseline_energy_kwh": float(baseline_energy),
        "slope_kwh_per_year": float(slope),
    }
    return annual_predictions, envelope, summary


def _plot_counterfactual_envelope(
    dataset: DatasetConfig,
    envelope: pd.DataFrame,
    slope: float,
    intercept: float,
    x0: float,
    figure_dir: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.fill_between(
        envelope["train_year"],
        envelope["min_predicted_energy_kwh"],
        envelope["max_predicted_energy_kwh"],
        alpha=0.25,
        label="Min-max predicted annual energy",
    )
    ax.plot(
        envelope["train_year"],
        envelope["mean_predicted_energy_kwh"],
        marker="o",
        label="Mean predicted annual energy",
    )
    fit_x = envelope["train_year"].to_numpy(dtype=float)
    fit_y = intercept + slope * (fit_x - x0)
    loss_rate = 100.0 * slope / intercept
    ax.plot(fit_x, fit_y, linestyle="--", label=f"Linear fit ({loss_rate:.2f}%/year)")
    ax.set_title(f"{dataset.display_name}: counterfactual envelope")
    ax.set_xlabel("Training year")
    ax.set_ylabel("Annual energy (kWh)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(figure_dir / f"{dataset.id}_counterfactual_envelope.png", dpi=160)
    plt.close(fig)


def _plot_training_bias(
    dataset: DatasetConfig,
    annual_predictions: pd.DataFrame,
    annual_observed: pd.DataFrame,
    analysis: AnalysisConfig,
    figure_dir: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    for year in analysis.counterfactual_selected_training_years:
        subset = annual_predictions[annual_predictions["train_year"] == year]
        if subset.empty:
            continue
        subset = subset.sort_values("eval_year")
        ax.plot(
            subset["eval_year"],
            subset["predicted_energy_kwh"],
            marker="o",
            label=f"Train {year}",
        )
    observed = annual_observed.sort_values("year")
    ax.plot(
        observed["year"],
        observed["observed_energy_kwh"],
        color="black",
        linewidth=2,
        marker="o",
        label="Observed",
    )
    ax.set_title(f"{dataset.display_name}: training-year bias")
    ax.set_xlabel("Evaluation year")
    ax.set_ylabel("Annual energy (kWh)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(figure_dir / f"{dataset.id}_counterfactual_training_bias.png", dpi=160)
    plt.close(fig)

