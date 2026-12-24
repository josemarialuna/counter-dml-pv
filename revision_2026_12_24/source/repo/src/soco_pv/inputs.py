from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import AnalysisConfig, DatasetConfig


COLUMN_ALIASES = {
    "power_kw": ["Active_Power"],
    "ghi": ["Global_Horizontal_Radiation"],
    "temp_air_c": ["Weather_Temperature_Celsius"],
    "daily_rainfall_mm": ["Weather_Daily_Rainfall"],
    "poa_global": ["Radiation_Global_Tilted", "Pyranometer_1"],
    "wind_speed": ["Wind_Speed"],
}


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

