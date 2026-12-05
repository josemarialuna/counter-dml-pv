from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
import pvlib
import rdtools
from rdtools.analysis_chains import TrendAnalysis
from sklearn.ensemble import RandomForestRegressor


matplotlib.use("Agg")
import matplotlib.pyplot as plt


COLUMN_ALIASES = {
    "power_kw": ["Active_Power"],
    "ghi": ["Global_Horizontal_Radiation"],
    "temp_air_c": ["Weather_Temperature_Celsius"],
    "daily_rainfall_mm": ["Weather_Daily_Rainfall"],
    "poa_global": ["Radiation_Global_Tilted", "Pyranometer_1"],
    "wind_speed": ["Wind_Speed"],
}


@dataclass
class DatasetConfig:
    id: str
    display_name: str
    path: Path
    power_dc_rated_kw: float | None
    gamma_pdc: float | None
    temperature_model: str | None


@dataclass
class RdtoolsCase:
    name: str
    min_poa_year_coverage: float
    min_power_year_coverage: float


@dataclass
class AnalysisConfig:
    timezone: str
    resample_frequency: str
    paper_year_start: int
    paper_year_end: int
    daily_coverage_threshold: float
    min_days_per_year: int
    counterfactual_eval_mode: str
    counterfactual_selected_training_years: list[int]
    rdtools_cases: list[RdtoolsCase]
    rdtools_default_gamma_pdc: float
    rdtools_default_temperature_model: str


def load_config(config_path: Path) -> tuple[AnalysisConfig, list[DatasetConfig]]:
    with config_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)

    analysis_payload = payload["analysis"]
    analysis = AnalysisConfig(
        timezone=analysis_payload["timezone"],
        resample_frequency=analysis_payload["resample_frequency"],
        paper_year_start=analysis_payload["paper_year_start"],
        paper_year_end=analysis_payload["paper_year_end"],
        daily_coverage_threshold=analysis_payload["daily_coverage_threshold"],
        min_days_per_year=analysis_payload["min_days_per_year"],
        counterfactual_eval_mode=analysis_payload["counterfactual_eval_mode"],
        counterfactual_selected_training_years=analysis_payload[
            "counterfactual_selected_training_years"
        ],
        rdtools_cases=[RdtoolsCase(**item) for item in analysis_payload["rdtools_cases"]],
        rdtools_default_gamma_pdc=analysis_payload["rdtools_default_gamma_pdc"],
        rdtools_default_temperature_model=analysis_payload[
            "rdtools_default_temperature_model"
        ],
    )

    datasets = [
        DatasetConfig(
            id=item["id"],
            display_name=item["display_name"],
            path=Path(item["path"]),
            power_dc_rated_kw=item["power_dc_rated_kw"],
            gamma_pdc=item["gamma_pdc"],
            temperature_model=item["temperature_model"],
        )
        for item in payload["datasets"]
    ]
    return analysis, datasets


def ensure_output_dirs(output_dir: Path) -> dict[str, Path]:
    figures = output_dir / "figures"
    per_dataset = output_dir / "per_dataset"
    output_dir.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    per_dataset.mkdir(parents=True, exist_ok=True)
    return {"root": output_dir, "figures": figures, "per_dataset": per_dataset}


def _temperature_model_parameters(model_name: str) -> dict[str, float]:
    alias_map = {
        "close_mount_glass_polymer": "insulated_back_glass_polymer",
    }
    resolved_name = alias_map.get(model_name, model_name)
    return pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][resolved_name]


def _estimate_power_rating_kw(series: pd.Series) -> float:
    positive = series[series > 0].dropna()
    if positive.empty:
        raise ValueError("Cannot estimate rated power from an empty positive-power series.")
    return float(positive.quantile(0.995))


def _resolve_input_columns(dataset_path: Path) -> dict[str, str | None]:
    available_columns = pd.read_csv(dataset_path, nrows=0).columns.tolist()
    resolved: dict[str, str | None] = {}
    for target_name, candidates in COLUMN_ALIASES.items():
        resolved[target_name] = next(
            (candidate for candidate in candidates if candidate in available_columns),
            None,
        )

    missing_required = [
        logical_name
        for logical_name in ["power_kw", "ghi", "temp_air_c"]
        if resolved[logical_name] is None
    ]
    if missing_required:
        raise ValueError(
            f"{dataset_path} is missing required input columns for: {', '.join(missing_required)}"
        )
    return resolved


def load_and_regularize_dataset(dataset: DatasetConfig, analysis: AnalysisConfig) -> pd.DataFrame:
    resolved_columns = _resolve_input_columns(dataset.path)
    usecols = ["timestamp"] + [
        source_name for source_name in resolved_columns.values() if source_name is not None
    ]
    raw = pd.read_csv(dataset.path, usecols=usecols)
    raw["timestamp"] = pd.to_datetime(raw["timestamp"], errors="coerce")
    raw = raw.dropna(subset=["timestamp"]).sort_values("timestamp")
    raw = raw.set_index("timestamp")

    if raw.index.tz is None:
        raw.index = raw.index.tz_localize(analysis.timezone)
    else:
        raw.index = raw.index.tz_convert(analysis.timezone)

    rename_map = {
        source_name: target_name
        for target_name, source_name in resolved_columns.items()
        if source_name is not None
    }
    regular = raw.resample(analysis.resample_frequency).asfreq().rename(columns=rename_map)

    for optional_column in ["daily_rainfall_mm", "poa_global", "wind_speed"]:
        if optional_column not in regular.columns:
            regular[optional_column] = np.nan

    for column in ["ghi", "poa_global"]:
        regular.loc[(regular[column] < -50) | (regular[column] > 5000), column] = np.nan
        regular.loc[regular[column] < 0, column] = 0

    regular.loc[(regular["temp_air_c"] < -100) | (regular["temp_air_c"] > 100), "temp_air_c"] = np.nan
    regular.loc[(regular["power_kw"] < -5) | (regular["power_kw"] > 5000), "power_kw"] = np.nan
    regular.loc[regular["power_kw"] < 0, "power_kw"] = 0
    regular.loc[regular["daily_rainfall_mm"] < 0, "daily_rainfall_mm"] = np.nan
    regular.loc[(regular["wind_speed"] < 0) | (regular["wind_speed"] > 100), "wind_speed"] = np.nan

    return regular


def summarize_coverage(
    dataset: DatasetConfig, regular: pd.DataFrame, analysis: AnalysisConfig
) -> pd.DataFrame:
    summary = (
        regular.assign(year=regular.index.year)
        .groupby("year")
        .agg(
            observed_points=("power_kw", "size"),
            power_coverage=("power_kw", lambda s: float(s.notna().mean())),
            ghi_coverage=("ghi", lambda s: float(s.notna().mean())),
            poa_coverage=("poa_global", lambda s: float(s.notna().mean())),
            temp_coverage=("temp_air_c", lambda s: float(s.notna().mean())),
            wind_coverage=("wind_speed", lambda s: float(s.notna().mean())),
        )
        .reset_index()
    )
    summary.insert(0, "dataset_id", dataset.id)
    summary.insert(1, "dataset_name", dataset.display_name)
    return summary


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


def prepare_rdtools_frame(
    dataset: DatasetConfig,
    regular: pd.DataFrame,
    case: RdtoolsCase,
    analysis: AnalysisConfig,
) -> tuple[pd.DataFrame, list[int]]:
    year_summary = (
        regular.assign(year=regular.index.year)
        .groupby("year")
        .agg(
            power_coverage=("power_kw", lambda s: float(s.notna().mean())),
            poa_coverage=("poa_global", lambda s: float(s.notna().mean())),
        )
    )

    selected_years = [
        int(year)
        for year, row in year_summary.iterrows()
        if analysis.paper_year_start <= int(year) <= analysis.paper_year_end
        and row["power_coverage"] >= case.min_power_year_coverage
        and row["poa_coverage"] >= case.min_poa_year_coverage
    ]
    rd_frame = regular[regular.index.year.isin(selected_years)].copy()
    return rd_frame, selected_years


def run_rdtools_analysis(
    dataset: DatasetConfig,
    regular: pd.DataFrame,
    analysis: AnalysisConfig,
    case: RdtoolsCase,
    figure_dir: Path,
) -> dict[str, Any]:
    rd_frame, selected_years = prepare_rdtools_frame(dataset, regular, case, analysis)
    if len(selected_years) < 2:
        return {
            "dataset_id": dataset.id,
            "dataset_name": dataset.display_name,
            "rdtools_case": case.name,
            "status": "skipped",
            "reason": "Fewer than two years passed the rdtools coverage thresholds.",
            "selected_years": selected_years,
        }

    gamma_pdc = dataset.gamma_pdc or analysis.rdtools_default_gamma_pdc
    temperature_model_name = (
        dataset.temperature_model or analysis.rdtools_default_temperature_model
    )
    power_dc_rated_kw = dataset.power_dc_rated_kw or _estimate_power_rating_kw(rd_frame["power_kw"])

    wind_speed = rd_frame["wind_speed"].copy()
    if wind_speed.notna().any():
        wind_speed = wind_speed.fillna(float(wind_speed.median()))
    else:
        wind_speed = wind_speed.fillna(1.0)

    trend = TrendAnalysis(
        pv=rd_frame["power_kw"],
        poa_global=rd_frame["poa_global"],
        temperature_ambient=rd_frame["temp_air_c"],
        gamma_pdc=gamma_pdc,
        aggregation_freq="D",
        windspeed=wind_speed,
        temperature_model=_temperature_model_parameters(temperature_model_name),
        power_dc_rated=power_dc_rated_kw,
    )
    trend.sensor_analysis()

    result = _extract_rdtools_result(trend, dataset, case, selected_years, power_dc_rated_kw)
    _plot_rdtools_summary(trend, dataset, case, figure_dir)
    return result


def _extract_rdtools_result(
    trend: TrendAnalysis,
    dataset: DatasetConfig,
    case: RdtoolsCase,
    selected_years: list[int],
    power_dc_rated_kw: float,
) -> dict[str, Any]:
    result = {
        "dataset_id": dataset.id,
        "dataset_name": dataset.display_name,
        "rdtools_case": case.name,
        "status": "ok",
        "selected_years": selected_years,
        "power_dc_rated_kw": power_dc_rated_kw,
    }

    sensor_results = getattr(trend, "results", {}).get("sensor", {})
    yoy_result = sensor_results.get("yoy_degradation", {})

    if isinstance(yoy_result, dict):
        result["rd_pct_per_year"] = yoy_result.get("p50_rd")
        confidence_interval = yoy_result.get("rd_confidence_interval", [None, None])
        result["rd_ci_low_pct"] = confidence_interval[0]
        result["rd_ci_high_pct"] = confidence_interval[1]

        calc_info = yoy_result.get("calc_info", {})
        yoy_values = calc_info.get("YoY_values")
        usage_of_points = calc_info.get("usage_of_points")
        renormalizing_factor = calc_info.get("renormalizing_factor")
        result["renormalizing_factor"] = renormalizing_factor
        result["yoy_points"] = int(len(yoy_values)) if yoy_values is not None else None
        result["used_points"] = (
            int(np.nansum(usage_of_points.to_numpy()))
            if usage_of_points is not None
            else None
        )
        exceedance_level = calc_info.get("exceedance_level")
        result["exceedance_level"] = float(exceedance_level) if exceedance_level is not None else None

    normalized_yield = getattr(trend, "normalized_yield", None)
    if normalized_yield is not None:
        result["normalized_points"] = int(normalized_yield.dropna().shape[0])

    if result.get("rd_pct_per_year") is None:
        raise RuntimeError(
            f"rdtools finished for {dataset.id} but the expected YOY results were not found."
        )

    return result


def _plot_rdtools_summary(
    trend: TrendAnalysis,
    dataset: DatasetConfig,
    case: RdtoolsCase,
    figure_dir: Path,
) -> None:
    fig = trend.plot_degradation_summary("sensor")
    fig.suptitle(f"{dataset.display_name}: rdtools YOY ({case.name})")
    fig.tight_layout()
    fig.savefig(figure_dir / f"{dataset.id}_rdtools_{case.name}_degradation.png", dpi=160)
    plt.close(fig)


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


def run_pipeline(config_path: Path, output_dir: Path) -> dict[str, pd.DataFrame]:
    analysis, datasets = load_config(config_path)
    output_dirs = ensure_output_dirs(output_dir)

    coverage_frames: list[pd.DataFrame] = []
    daily_frames: list[pd.DataFrame] = []
    counterfactual_prediction_frames: list[pd.DataFrame] = []
    counterfactual_summary_rows: list[dict[str, Any]] = []
    rdtools_summary_rows: list[dict[str, Any]] = []

    for dataset in datasets:
        regular = load_and_regularize_dataset(dataset, analysis)
        coverage = summarize_coverage(dataset, regular, analysis)
        coverage_frames.append(coverage)

        daily = aggregate_daily_counterfactual(dataset, regular, analysis)
        daily_frames.append(daily.reset_index().rename(columns={"index": "date"}))

        annual_predictions, envelope, cf_summary = run_counterfactual_analysis(
            dataset,
            daily,
            analysis,
            output_dirs["figures"],
        )
        counterfactual_prediction_frames.append(annual_predictions)
        counterfactual_summary_rows.append(cf_summary)

        envelope.to_csv(
            output_dirs["per_dataset"] / f"{dataset.id}_counterfactual_envelope.csv",
            index=False,
        )
        for case in analysis.rdtools_cases:
            rdtools_summary_rows.append(
                run_rdtools_analysis(
                    dataset,
                    regular,
                    analysis,
                    case,
                    output_dirs["figures"],
                )
            )

    coverage_summary = pd.concat(coverage_frames, ignore_index=True)
    counterfactual_daily_summary = pd.concat(daily_frames, ignore_index=True)
    counterfactual_annual_predictions = pd.concat(
        counterfactual_prediction_frames, ignore_index=True
    )
    counterfactual_summary = pd.DataFrame(counterfactual_summary_rows)
    rdtools_summary = pd.DataFrame(rdtools_summary_rows)
    comparison_summary = build_comparison_table(counterfactual_summary, rdtools_summary)

    coverage_summary.to_csv(output_dirs["root"] / "coverage_summary.csv", index=False)
    counterfactual_daily_summary.to_csv(
        output_dirs["root"] / "counterfactual_daily_summary.csv", index=False
    )
    counterfactual_annual_predictions.to_csv(
        output_dirs["root"] / "counterfactual_annual_predictions.csv", index=False
    )
    counterfactual_summary.to_csv(
        output_dirs["root"] / "counterfactual_summary.csv", index=False
    )
    rdtools_summary.to_csv(output_dirs["root"] / "rdtools_summary.csv", index=False)
    comparison_summary.to_csv(output_dirs["root"] / "comparison_summary.csv", index=False)

    run_metadata = {
        "config_path": str(config_path),
        "output_dir": str(output_dir),
        "rdtools_version": getattr(rdtools, "__version__", "unknown"),
        "pvlib_version": getattr(pvlib, "__version__", "unknown"),
        "datasets": [dataset.id for dataset in datasets],
    }
    with (output_dirs["root"] / "run_metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(run_metadata, handle, indent=2)

    return {
        "coverage_summary": coverage_summary,
        "counterfactual_daily_summary": counterfactual_daily_summary,
        "counterfactual_annual_predictions": counterfactual_annual_predictions,
        "counterfactual_summary": counterfactual_summary,
        "rdtools_summary": rdtools_summary,
        "comparison_summary": comparison_summary,
    }
