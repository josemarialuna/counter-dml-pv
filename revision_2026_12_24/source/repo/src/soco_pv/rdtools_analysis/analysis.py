from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pandas as pd
import pvlib
from rdtools.analysis_chains import TrendAnalysis

from ..config import AnalysisConfig, DatasetConfig, RdtoolsCase


matplotlib.use("Agg")
import matplotlib.pyplot as plt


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

