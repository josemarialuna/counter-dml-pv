"""Compatibility imports for the original comparison package."""

from soco_pv.comparison import build_comparison_table, ensure_output_dirs, run_pipeline
from soco_pv.config import AnalysisConfig, DatasetConfig, RdtoolsCase, load_config
from soco_pv.counterfactual import aggregate_daily_counterfactual, run_counterfactual_analysis
from soco_pv.inputs import COLUMN_ALIASES, load_and_regularize_dataset, summarize_coverage
from soco_pv.rdtools_analysis import prepare_rdtools_frame, run_rdtools_analysis

__all__ = [
    "AnalysisConfig",
    "COLUMN_ALIASES",
    "DatasetConfig",
    "RdtoolsCase",
    "aggregate_daily_counterfactual",
    "build_comparison_table",
    "ensure_output_dirs",
    "load_and_regularize_dataset",
    "load_config",
    "prepare_rdtools_frame",
    "run_counterfactual_analysis",
    "run_pipeline",
    "run_rdtools_analysis",
    "summarize_coverage",
]
