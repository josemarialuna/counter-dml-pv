from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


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

