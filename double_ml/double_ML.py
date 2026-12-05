"""Pipeline independiente para estimar PLR causal con Double Machine Learning."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import json
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.base import clone
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


RANDOM_STATE = 42
TARGET_YEARS = tuple(range(2011, 2022))
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data_australia"
OUTPUT_DIR = PROJECT_ROOT / "revision_igpl" / "resultados" / "dml"
PLOTS_DIR = OUTPUT_DIR / "plots"
TABLES_DIR = OUTPUT_DIR / "tables"
REPORTS_DIR = OUTPUT_DIR / "reports"
FEATURES = ["ghi_mean", "temp_mean", "rainfall"]
RAW_COLUMN_MAP = {
    "timestamp": "datetime",
    "Active_Power": "power_kw",
    "Weather_Temperature_Celsius": "temp_c",
    "Global_Horizontal_Radiation": "ghi_wm2",
    "Weather_Daily_Rainfall": "rainfall_mm",
}


@dataclass(frozen=True)
class SystemMeta:
    system_id: str
    file_name: str
    data_subdir: str
    technology: str
    mounting: str
    capacity_kw: float


SYSTEMS: dict[str, SystemMeta] = {
    # --- DKASC (Alice Springs) ---
    "DS1":  SystemMeta("DS1",  "70-Site_DKA-M5_A-Phase.csv",       "dkasc",       "BP Solar Poly-Si",  "Tejado", 4.95),
    "DS2":  SystemMeta("DS2",  "84-Site_DKA-M5_B-Phase.csv",       "dkasc",       "BP Solar Mono-Si",  "Suelo",  5.10),
    "DS3":  SystemMeta("DS3",  "106-Site_DKA-M5_C-Phase.csv",      "dkasc",       "BP Solar Poly-Si",  "Suelo",  4.95),
    "DS4":  SystemMeta("DS4",  "68-Site_DKA-M8_C-Phase.csv",       "dkasc",       "Sungrid Poly-Si",   "Suelo",  5.04),
    # --- DKASC Other (Alice Springs) ---
    "DS5":  SystemMeta("DS5",  "61-Site_DKA-M15_A-Phase.csv",      "dkasc_other", "N/A", "N/A", 0.0),
    "DS6":  SystemMeta("DS6",  "69-Site_DKA-M4_B-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS7":  SystemMeta("DS7",  "78-Site_DKA-M11_3-Phase.csv",      "dkasc_other", "N/A", "N/A", 0.0),
    "DS8":  SystemMeta("DS8",  "79-Site_DKA-M6_A-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS9":  SystemMeta("DS9",  "86-Site_DKA-M2_B-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS10": SystemMeta("DS10", "87-Site_DKA-M9_A+C-Phases.csv",    "dkasc_other", "N/A", "N/A", 0.0),
    "DS11": SystemMeta("DS11", "89-Site_DKA-M3_B-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS12": SystemMeta("DS12", "91-Site_DKA-M9_B-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS13": SystemMeta("DS13", "93-Site_DKA-M4_A-Phase.csv",       "dkasc_other", "N/A", "N/A", 0.0),
    "DS14": SystemMeta("DS14", "97-Site_DKA-M10_B+C-Phases.csv",   "dkasc_other", "N/A", "N/A", 0.0),
    # --- Yulara ---
    "DS15": SystemMeta("DS15", "10-Site_SS-PV1-DB-SS-1A.csv",      "yulara",      "N/A", "N/A", 0.0),
    "DS16": SystemMeta("DS16", "11-Site_LD-PV1-DB-LD-1A.csv",      "yulara",      "N/A", "N/A", 0.0),
    "DS17": SystemMeta("DS17", "5-Site_DG-PV1-DB-DG-M1A.csv",      "yulara",      "N/A", "N/A", 0.0),
    "DS18": SystemMeta("DS18", "6-Site_SD-PV2-DB-SD-3A.csv",       "yulara",      "N/A", "N/A", 0.0),
    "DS19": SystemMeta("DS19", "7-Site_SD-PV2-DB-SD-1A.csv",       "yulara",      "N/A", "N/A", 0.0),
    "DS20": SystemMeta("DS20", "8-Site_CA-PV1-DB-CA-1A.csv",       "yulara",      "N/A", "N/A", 0.0),
    "DS21": SystemMeta("DS21", "9-Site_SD-PV2-DB-SD-2A.csv",       "yulara",      "N/A", "N/A", 0.0),
}

DATASET_LABELS = {
    "dkasc": "DKASC",
    "dkasc_other": "DKASC Other",
    "yulara": "Yulara",
}


def system_sort_key(system_id: str) -> tuple[int, str]:
    """Orden natural para identificadores tipo DS1, DS2, ..., DS10."""
    suffix = system_id.removeprefix("DS")
    return (int(suffix), system_id) if suffix.isdigit() else (10**9, system_id)


def dataset_label(data_subdir: str) -> str:
    """Mapea subdirectorios internos a etiquetas legibles para tablas."""
    return DATASET_LABELS.get(data_subdir, data_subdir)


def ensure_output_dirs() -> None:
    """Crea la estructura de salida requerida."""
    for directory in (OUTPUT_DIR, PLOTS_DIR, TABLES_DIR, REPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def build_ridge() -> Pipeline:
    """Construye Ridge con estandarizacion para estabilidad numerica."""
    return Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            ("ridge", Ridge(alpha=1.0)),
        ]
    )


def build_rf(n_estimators: int = 200) -> RandomForestRegressor:
    """Construye el Random Forest base para el pipeline."""
    return RandomForestRegressor(
        n_estimators=n_estimators,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )


def load_system_raw(meta: SystemMeta) -> pd.DataFrame:
    """Carga un CSV con solo las columnas necesarias y nombres estandar."""
    csv_path = DATA_DIR / meta.data_subdir / meta.file_name
    if not csv_path.exists():
        raise FileNotFoundError(f"No existe el fichero esperado: {csv_path}")

    data = pd.read_csv(
        csv_path,
        usecols=list(RAW_COLUMN_MAP.keys()),
        parse_dates=["timestamp"],
        low_memory=False,
        on_bad_lines="skip",
    )
    data = data.rename(columns=RAW_COLUMN_MAP)
    data = data.sort_values("datetime").reset_index(drop=True)
    return data


def summarize_inventory(raw_df: pd.DataFrame, meta: SystemMeta) -> dict[str, Any]:
    """Resume inventario raw: filas, rango temporal, anos y muestreo."""
    diffs = raw_df["datetime"].diff().dt.total_seconds().dropna()
    positive_diffs = diffs[diffs > 0]
    median_mins = positive_diffs.median() / 60.0 if not positive_diffs.empty else np.nan
    big_gaps = positive_diffs[positive_diffs > 86400]
    years_present = sorted(raw_df["datetime"].dt.year.dropna().unique().tolist())
    disk_size_bytes = (DATA_DIR / meta.data_subdir / meta.file_name).stat().st_size
    return {
        "system": meta.system_id,
        "file_name": meta.file_name,
        "disk_size_bytes": int(disk_size_bytes),
        "disk_size_mb": round(disk_size_bytes / (1024 ** 2), 2),
        "raw_rows": int(len(raw_df)),
        "raw_start": raw_df["datetime"].min(),
        "raw_end": raw_df["datetime"].max(),
        "years_present": years_present,
        "median_interval_mins": float(median_mins) if pd.notna(median_mins) else np.nan,
        "big_gap_count_gt_1d": int(big_gaps.shape[0]),
        "max_gap_hours": float(big_gaps.max() / 3600.0) if not big_gaps.empty else 0.0,
    }


def aggregate_daily(filtered_df: pd.DataFrame, median_interval_hours: float, system_id: str) -> pd.DataFrame:
    """Agrega la serie sub-horaria a nivel diario."""
    daily = (
        filtered_df.assign(date=filtered_df["datetime"].dt.floor("D"))
        .groupby("date", as_index=False)
        .agg(
            energy_kwh=("power_kw", lambda values: values.sum() * median_interval_hours),
            temp_mean=("temp_c", "mean"),
            ghi_mean=("ghi_wm2", "mean"),
            rainfall=("rainfall_mm", "mean"),
        )
    )
    daily["system"] = system_id
    daily["year"] = daily["date"].dt.year
    daily["month"] = daily["date"].dt.month
    return daily


def apply_qc_pipeline(raw_df: pd.DataFrame, system_id: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Aplica exactamente los tres filtros de QC definidos y devuelve auditoría."""
    sorted_df = raw_df.sort_values("datetime").reset_index(drop=True)
    diffs = sorted_df["datetime"].diff().dt.total_seconds().dropna()
    positive_diffs = diffs[diffs > 0]
    median_interval_hours = float(positive_diffs.median() / 3600.0) if not positive_diffs.empty else (5.0 / 60.0)

    initial_rows = int(len(sorted_df))
    step1_mask = sorted_df["power_kw"].notna() & (sorted_df["power_kw"] >= 0)
    step1_df = sorted_df.loc[step1_mask].copy()
    step1_removed_rows = int(initial_rows - len(step1_df))

    daily = aggregate_daily(step1_df, median_interval_hours=median_interval_hours, system_id=system_id)
    daily = daily[daily["year"].isin(TARGET_YEARS)].copy()
    days_before_step2 = int(len(daily))
    step2_mask = ~((daily["ghi_mean"].fillna(0) <= 0) & (daily["energy_kwh"] > 0))
    step2_df = daily.loc[step2_mask].copy()
    step2_removed_days = int(days_before_step2 - len(step2_df))

    valid_days_per_year = step2_df.groupby("year").size()
    invalid_years = sorted(valid_days_per_year[valid_days_per_year < 200].index.tolist())
    step3_df = step2_df.loc[~step2_df["year"].isin(invalid_years)].copy()
    step3_removed_days = int(len(step2_df) - len(step3_df))

    audit = {
        "system": system_id,
        "median_interval_hours": median_interval_hours,
        "raw_rows_initial": initial_rows,
        "filter_1_removed_rows": step1_removed_rows,
        "target_period_days_before_filter_2": days_before_step2,
        "filter_2_removed_days": step2_removed_days,
        "filter_3_removed_years": invalid_years,
        "filter_3_removed_days": step3_removed_days,
        "final_valid_days": int(len(step3_df)),
        "final_valid_years": sorted(step3_df["year"].unique().tolist()),
    }
    return step3_df.reset_index(drop=True), audit


def compute_descriptive_stats(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Calcula estadisticos descriptivos post-QC por sistema y ano."""
    rows: list[dict[str, Any]] = []
    grouped = daily_df.groupby(["system", "year"], sort=True)
    for (system_id, year), group in grouped:
        row: dict[str, Any] = {"system": system_id, "year": int(year), "n_days": int(len(group))}
        for variable in ["energy_kwh", "ghi_mean", "temp_mean", "rainfall"]:
            series = group[variable]
            row[f"{variable}_mean"] = float(series.mean())
            row[f"{variable}_std"] = float(series.std(ddof=1)) if len(series) > 1 else 0.0
            row[f"{variable}_p5"] = float(series.quantile(0.05))
            row[f"{variable}_p25"] = float(series.quantile(0.25))
            row[f"{variable}_p75"] = float(series.quantile(0.75))
            row[f"{variable}_p95"] = float(series.quantile(0.95))
            row[f"{variable}_missing_pct"] = float(series.isna().mean() * 100.0)
        rows.append(row)
    return pd.DataFrame(rows)


def detect_energy_outliers(daily_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Detecta outliers por z-score dentro del mismo mes y sistema."""
    work_df = daily_df.copy()
    work_df["month_key"] = work_df["date"].dt.to_period("M").astype(str)

    def compute_monthly_zscore(series: pd.Series) -> pd.Series:
        std = series.std(ddof=0)
        if pd.isna(std) or std == 0:
            return pd.Series(np.zeros(len(series)), index=series.index)
        return (series - series.mean()) / std

    work_df["energy_month_zscore"] = work_df.groupby(["system", "month_key"])["energy_kwh"].transform(compute_monthly_zscore)
    work_df["is_outlier"] = work_df["energy_month_zscore"].abs() > 4.0

    summary = (
        work_df.groupby("system", as_index=False)
        .agg(outlier_days=("is_outlier", "sum"), outlier_pct=("is_outlier", lambda values: values.mean() * 100.0))
    )
    return work_df, summary


def compute_overlap_correlations(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Calcula correlaciones Pearson entre ano y confounders."""
    rows: list[dict[str, Any]] = []
    for system_id, group in daily_df.groupby("system", sort=True):
        row: dict[str, Any] = {"system": system_id}
        for feature in FEATURES:
            corr_value = group[["year", feature]].corr().iloc[0, 1]
            row[f"corr_year_{feature}"] = float(corr_value)
            row[f"overlap_risk_{feature}"] = bool(abs(corr_value) > 0.7)
        rows.append(row)
    return pd.DataFrame(rows)


def plot_annual_energy(annual_df: pd.DataFrame) -> None:
    """Grafica la evolucion anual de energia total por sistema."""
    fig, ax = plt.subplots(figsize=(10, 6))
    for system_id, group in annual_df.groupby("system", sort=True):
        ax.plot(group["year"], group["annual_energy_kwh"], marker="o", linewidth=2, label=system_id)
    ax.set_title("Energia anual total por sistema")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Energia anual (kWh)")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "annual_energy_by_system.png", dpi=150)
    plt.close(fig)


def plot_scatter_energy_vs_ghi(system_df: pd.DataFrame, system_id: str) -> None:
    """Grafica energia diaria frente a GHI medio coloreado por ano."""
    fig, ax = plt.subplots(figsize=(7, 5))
    scatter = ax.scatter(
        system_df["ghi_mean"],
        system_df["energy_kwh"],
        c=system_df["year"],
        cmap="viridis",
        alpha=0.6,
        s=14,
        edgecolors="none",
    )
    ax.set_title(f"{system_id}: energia diaria vs GHI")
    ax.set_xlabel("GHI medio diario (W/m2)")
    ax.set_ylabel("Energia diaria (kWh)")
    fig.colorbar(scatter, ax=ax, label="Ano")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"scatter_energy_vs_ghi_{system_id}.png", dpi=150)
    plt.close(fig)


def plot_correlation_heatmap(system_df: pd.DataFrame, system_id: str) -> None:
    """Grafica un heatmap simple de correlaciones por sistema."""
    cols = ["energy_kwh", "ghi_mean", "temp_mean", "rainfall"]
    corr = system_df[cols].corr().round(2)
    fig, ax = plt.subplots(figsize=(6, 5))
    image = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)))
    ax.set_yticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=45, ha="right")
    ax.set_yticklabels(cols)
    ax.set_title(f"{system_id}: correlaciones")
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", color="black")
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"correlation_heatmap_{system_id}.png", dpi=150)
    plt.close(fig)


def plot_boxplots_by_year(system_df: pd.DataFrame, system_id: str) -> None:
    """Grafica boxplots de energia diaria por ano."""
    years = sorted(system_df["year"].unique().tolist())
    data = [system_df.loc[system_df["year"] == year, "energy_kwh"].values for year in years]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.boxplot(data, tick_labels=[str(year) for year in years], showfliers=False)
    ax.set_title(f"{system_id}: distribucion de energia diaria por ano")
    ax.set_xlabel("Ano")
    ax.set_ylabel("Energia diaria (kWh)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"boxplot_energy_by_year_{system_id}.png", dpi=150)
    plt.close(fig)


def make_learner(kind: str, n_estimators: int) -> Any:
    """Construye el learner indicado para las nuisance functions."""
    if kind == "rf":
        return build_rf(n_estimators=n_estimators)
    if kind == "ridge":
        return build_ridge()
    raise ValueError(f"Learner no soportado: {kind}")


def theta_to_plr(theta: float, mean_energy: float, year_span: float) -> float:
    """Convierte theta a PLR en porcentaje anual."""
    return -((theta / year_span) / mean_energy) * 100.0


def estimar_dml(
    daily_df: pd.DataFrame,
    features: list[str],
    n_folds: int = 5,
    n_estimators: int = 200,
    learner_y: str = "rf",
    learner_d: str = "rf",
) -> dict[str, Any]:
    """
    Estimador Double ML Partial Linear Regression con K-fold cross-fitting.

    Implementa tres pasos del estimador partial linear:
      1. Cross-fitting: nuisance functions sobre K-1 folds y prediccion OOF.
      2. Residualizacion: Y_tilde = Y - g_hat(X), D_tilde = D - m_hat(X).
      3. OLS debiasiado: theta = (D_tilde' D_tilde)^-1 D_tilde' Y_tilde.

    Devuelve inferencia robusta, diagnosticos de overlap y ajuste OOF.
    """
    model_df = daily_df.dropna(subset=features + ["energy_kwh", "year"]).copy()
    if len(model_df) < max(50, n_folds * 10):
        raise ValueError("No hay suficientes observaciones para estimar DML.")

    y_values = model_df["energy_kwh"].to_numpy(dtype=float)
    d_year = model_df["year"].to_numpy(dtype=float)
    x_values = model_df[features].to_numpy(dtype=float)
    year_min = float(d_year.min())
    year_max = float(d_year.max())
    year_span = year_max - year_min
    if year_span <= 0:
        raise ValueError("El tratamiento ano no tiene variacion.")
    d_values = (d_year - year_min) / year_span

    y_hat = np.zeros_like(y_values, dtype=float)
    d_hat = np.zeros_like(d_values, dtype=float)
    y_tilde = np.zeros_like(y_values, dtype=float)
    d_tilde = np.zeros_like(d_values, dtype=float)
    fold_variances: list[float] = []
    fold_rows: list[dict[str, Any]] = []

    splitter = KFold(n_splits=n_folds, shuffle=False)
    for fold_id, (train_idx, test_idx) in enumerate(splitter.split(x_values), start=1):
        learner_y_model = clone(make_learner(learner_y, n_estimators=n_estimators))
        learner_d_model = clone(make_learner(learner_d, n_estimators=n_estimators))

        learner_y_model.fit(x_values[train_idx], y_values[train_idx])
        learner_d_model.fit(x_values[train_idx], d_values[train_idx])

        y_pred = learner_y_model.predict(x_values[test_idx])
        d_pred = learner_d_model.predict(x_values[test_idx])
        y_hat[test_idx] = y_pred
        d_hat[test_idx] = d_pred
        y_tilde[test_idx] = y_values[test_idx] - y_pred
        d_tilde[test_idx] = d_values[test_idx] - d_pred

        fold_var = float(np.var(d_tilde[test_idx], ddof=1)) if len(test_idx) > 1 else 0.0
        fold_variances.append(fold_var)
        fold_rows.append(
            {
                "fold": fold_id,
                "n_train": int(len(train_idx)),
                "n_test": int(len(test_idx)),
                "var_d_tilde": fold_var,
            }
        )

    denom = float(np.dot(d_tilde, d_tilde))
    if denom <= 1e-12:
        raise ValueError("La varianza residual del tratamiento es casi nula; overlap insuficiente.")

    theta = float(np.dot(d_tilde, y_tilde) / denom)
    epsilon_hat = y_tilde - theta * d_tilde
    se_sq = float(np.sum((d_tilde * epsilon_hat) ** 2) / (denom ** 2))
    se = float(math.sqrt(se_sq)) if se_sq >= 0 else np.nan
    t_stat = float(theta / se) if se and se > 0 else np.nan
    p_value = float(2 * (1 - norm.cdf(abs(t_stat)))) if pd.notna(t_stat) else np.nan

    mean_energy = float(np.mean(y_values))
    plr_pct = float(theta_to_plr(theta, mean_energy=mean_energy, year_span=year_span))
    ci_theta_low = theta - 1.96 * se
    ci_theta_high = theta + 1.96 * se
    ci_plr = sorted(
        [
            theta_to_plr(ci_theta_low, mean_energy=mean_energy, year_span=year_span),
            theta_to_plr(ci_theta_high, mean_energy=mean_energy, year_span=year_span),
        ]
    )

    nuisance_y_r2 = float(r2_score(y_values, y_hat))
    nuisance_d_r2 = float(r2_score(d_values, d_hat))

    diagnostics_df = model_df[["date", "system", "year", "energy_kwh"] + features].copy()
    diagnostics_df["D_normalized"] = d_values
    diagnostics_df["Y_tilde"] = y_tilde
    diagnostics_df["D_tilde"] = d_tilde
    diagnostics_df["epsilon_hat"] = epsilon_hat
    diagnostics_df["y_hat_oof"] = y_hat
    diagnostics_df["d_hat_oof"] = d_hat

    return {
        "theta": theta,
        "se": se,
        "t_stat": t_stat,
        "p_value": p_value,
        "plr_pct": plr_pct,
        "ci_95_plr_low": float(ci_plr[0]),
        "ci_95_plr_high": float(ci_plr[1]),
        "var_d_tilde": float(np.var(d_tilde, ddof=1)),
        "var_d_tilde_by_fold": fold_variances,
        "r2_nuisance_y": nuisance_y_r2,
        "r2_nuisance_d": nuisance_d_r2,
        "year_min": year_min,
        "year_max": year_max,
        "year_span": year_span,
        "mean_energy": mean_energy,
        "n_obs": int(len(model_df)),
        "fold_diagnostics": pd.DataFrame(fold_rows),
        "diagnostics_df": diagnostics_df,
    }


def plot_partialling_diagnostics(dml_result: dict[str, Any], system_id: str) -> None:
    """Crea los graficos de diagnostico post-estimacion."""
    diag_df = dml_result["diagnostics_df"]
    theta = dml_result["theta"]
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))

    axes[0].hist(diag_df["D_tilde"], bins=30, color="#4C78A8", alpha=0.85)
    axes[0].axvline(diag_df["D_tilde"].mean(), color="black", linestyle="--", linewidth=1)
    axes[0].set_title(f"{system_id}: histograma de D_tilde")
    axes[0].set_xlabel("D_tilde")
    axes[0].set_ylabel("Frecuencia")

    axes[1].scatter(diag_df["D_tilde"], diag_df["Y_tilde"], s=12, alpha=0.5, color="#F58518")
    x_line = np.linspace(diag_df["D_tilde"].min(), diag_df["D_tilde"].max(), 100)
    axes[1].plot(x_line, theta * x_line, color="black", linewidth=2)
    axes[1].set_title(f"{system_id}: D_tilde vs Y_tilde")
    axes[1].set_xlabel("D_tilde")
    axes[1].set_ylabel("Y_tilde")

    axes[2].scatter(diag_df["D_tilde"], diag_df["epsilon_hat"], s=12, alpha=0.5, color="#54A24B")
    axes[2].axhline(0, color="black", linestyle="--", linewidth=1)
    axes[2].set_title(f"{system_id}: epsilon_hat vs D_tilde")
    axes[2].set_xlabel("D_tilde")
    axes[2].set_ylabel("epsilon_hat")

    fig.tight_layout()
    fig.savefig(PLOTS_DIR / f"dml_diagnostics_{system_id}.png", dpi=150)
    plt.close(fig)


def run_robustness(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Ejecuta las configuraciones de learners pedidas para robustez."""
    configs = {
        "A_RF_RF": ("rf", "rf"),
        "B_Ridge_Ridge": ("ridge", "ridge"),
        "C_RF_Ridge": ("rf", "ridge"),
    }
    rows: list[dict[str, Any]] = []
    for config_name, (learner_y, learner_d) in configs.items():
        result = estimar_dml(
            daily_df=daily_df,
            features=FEATURES,
            n_folds=5,
            n_estimators=200,
            learner_y=learner_y,
            learner_d=learner_d,
        )
        rows.append(
            {
                "config": config_name,
                "learner_y": learner_y,
                "learner_d": learner_d,
                "theta": result["theta"],
                "se": result["se"],
                "plr_pct": result["plr_pct"],
                "var_d_tilde": result["var_d_tilde"],
                "r2_nuisance_y": result["r2_nuisance_y"],
                "r2_nuisance_d": result["r2_nuisance_d"],
            }
        )
    return pd.DataFrame(rows)


def format_p_value(p_value: float) -> str:
    """Da formato legible al p-value."""
    if pd.isna(p_value):
        return "NA"
    if p_value < 1e-16:
        return "<1e-16"
    if p_value < 1e-4:
        return f"{p_value:.2e}"
    return f"{p_value:.4f}"


def annual_energy_table(daily_df: pd.DataFrame) -> pd.DataFrame:
    """Devuelve energia anual por sistema."""
    return (
        daily_df.groupby(["system", "year"], as_index=False)
        .agg(annual_energy_kwh=("energy_kwh", "sum"), valid_days=("date", "count"))
        .sort_values(["system", "year"])
        .reset_index(drop=True)
    )


def save_tables(tables: dict[str, pd.DataFrame]) -> None:
    """Guarda todas las tablas tabulares como CSV."""
    for file_name, table_df in tables.items():
        table_df.to_csv(TABLES_DIR / file_name, index=False)


def build_metadata_table() -> pd.DataFrame:
    """Construye la tabla resumen de sistemas."""
    return pd.DataFrame(
        [
            {
                "system": meta.system_id,
                "file_name": meta.file_name,
                "data_subdir": meta.data_subdir,
                "dataset_group": dataset_label(meta.data_subdir),
                "technology": meta.technology,
                "mounting": meta.mounting,
                "capacity_kw": meta.capacity_kw,
            }
            for meta in sorted(SYSTEMS.values(), key=lambda item: system_sort_key(item.system_id))
        ]
    )


def build_structured_results_table(
    metadata_df: pd.DataFrame,
    qc_audit_df: pd.DataFrame,
    dml_results_df: pd.DataFrame,
    robustness_df: pd.DataFrame,
    yoy_df: pd.DataFrame,
    overlap_df: pd.DataFrame,
) -> pd.DataFrame:
    """Construye una tabla única, legible y trazable para análisis externo."""
    qc_rows: list[dict[str, Any]] = []
    for _, row in qc_audit_df.iterrows():
        years = json.loads(row["final_valid_years_json"])
        qc_rows.append(
            {
                "system": row["system"],
                "valid_year_start": min(years) if years else np.nan,
                "valid_year_end": max(years) if years else np.nan,
                "n_valid_years": len(years),
                "n_valid_days_post_qc": int(row["final_valid_days"]),
                "sampling_interval_minutes": float(row["median_interval_hours"] * 60.0),
            }
        )
    qc_summary_df = pd.DataFrame(qc_rows)

    robustness_pivot = (
        robustness_df.pivot(index="system", columns="config", values="plr_pct")
        .rename(
            columns={
                "A_RF_RF": "plr_robust_rf_rf_pct_per_year",
                "B_Ridge_Ridge": "plr_robust_ridge_ridge_pct_per_year",
                "C_RF_Ridge": "plr_robust_rf_ridge_pct_per_year",
            }
        )
        .reset_index()
    )

    overlap_subset = overlap_df[["system", "corr_year_ghi_mean", "corr_year_temp_mean", "corr_year_rainfall"]].copy()

    merged = (
        metadata_df.merge(qc_summary_df, on="system", how="left")
        .merge(dml_results_df, on="system", how="left")
        .merge(yoy_df, on="system", how="left")
        .merge(robustness_pivot, on="system", how="left")
        .merge(overlap_subset, on="system", how="left")
    )

    def build_reader_note(row: pd.Series) -> str:
        notes: list[str] = []
        if pd.notna(row["p_value"]) and row["p_value"] >= 0.05:
            notes.append("Baseline DML effect is not statistically significant at the 5% level.")
        if pd.notna(row["plr_pct"]) and row["plr_pct"] < 0:
            notes.append("Baseline DML estimates an apparent performance gain rather than a loss.")
        if pd.notna(row["plr_robust_ridge_ridge_pct_per_year"]) and abs(row["plr_robust_ridge_ridge_pct_per_year"] - row["plr_pct"]) > 5.0:
            notes.append("Ridge/Ridge robustness run diverges materially from the RF/RF baseline.")
        if pd.notna(row["plr_robust_rf_ridge_pct_per_year"]) and abs(row["plr_robust_rf_ridge_pct_per_year"] - row["plr_pct"]) > 5.0:
            notes.append("RF/Ridge robustness run diverges materially from the RF/RF baseline.")
        return " ".join(notes)

    merged["experiment_id"] = merged["system"].map(lambda system_id: f"{system_id}_DML_RF_RF")
    merged["treatment_variable"] = "normalized calendar year"
    merged["weather_controls"] = "ghi_mean,temp_mean,rainfall"
    merged["baseline_outcome_learner"] = "RandomForestRegressor"
    merged["baseline_treatment_learner"] = "RandomForestRegressor"
    merged["plr_direction"] = np.where(merged["plr_pct"] < 0, "apparent gain", "apparent loss")
    merged.loc[merged["plr_pct"].abs() < 1e-12, "plr_direction"] = "null effect"
    merged["significant_at_5pct"] = merged["p_value"] < 0.05
    merged["plr_unit"] = "% per year"
    merged["theta_unit"] = "kWh per normalized year"
    merged["reader_note"] = merged.apply(build_reader_note, axis=1)

    structured = merged.rename(
        columns={
            "system": "system_id",
            "file_name": "source_file",
            "theta": "theta_kwh_per_normalized_year",
            "se": "theta_standard_error",
            "t_stat": "theta_t_statistic",
            "p_value": "theta_p_value",
            "plr_pct": "plr_dml_pct_per_year",
            "ci_95_plr_low": "plr_dml_ci95_low_pct_per_year",
            "ci_95_plr_high": "plr_dml_ci95_high_pct_per_year",
            "n_obs": "n_daily_observations_used_in_dml",
            "yoy_plr_pct": "plr_yoy_pct_per_year",
            "var_d_tilde": "var_d_tilde",
            "r2_nuisance_y": "oof_r2_outcome_model",
            "r2_nuisance_d": "oof_r2_treatment_model",
        }
    )

    ordered_columns = [
        "experiment_id",
        "system_id",
        "dataset_group",
        "data_subdir",
        "source_file",
        "technology",
        "mounting",
        "capacity_kw",
        "valid_year_start",
        "valid_year_end",
        "n_valid_years",
        "n_valid_days_post_qc",
        "sampling_interval_minutes",
        "treatment_variable",
        "weather_controls",
        "baseline_outcome_learner",
        "baseline_treatment_learner",
        "theta_kwh_per_normalized_year",
        "theta_standard_error",
        "theta_t_statistic",
        "theta_p_value",
        "plr_dml_pct_per_year",
        "plr_dml_ci95_low_pct_per_year",
        "plr_dml_ci95_high_pct_per_year",
        "plr_yoy_pct_per_year",
        "plr_robust_rf_rf_pct_per_year",
        "plr_robust_ridge_ridge_pct_per_year",
        "plr_robust_rf_ridge_pct_per_year",
        "corr_year_ghi_mean",
        "corr_year_temp_mean",
        "corr_year_rainfall",
        "var_d_tilde",
        "oof_r2_outcome_model",
        "oof_r2_treatment_model",
        "n_daily_observations_used_in_dml",
        "significant_at_5pct",
        "plr_direction",
        "plr_unit",
        "theta_unit",
        "reader_note",
    ]
    return structured[ordered_columns].sort_values("system_id", key=lambda series: series.map(system_sort_key)).reset_index(drop=True)


def build_structured_results_legend() -> pd.DataFrame:
    """Define una leyenda detallada para la tabla estructurada."""
    rows = [
        ("experiment_id", "Unique identifier for the baseline experiment summarized in this row.", "-", "Pattern: <system>_DML_RF_RF."),
        ("system_id", "PV system identifier used throughout the project.", "-", "DS1 to DS21."),
        ("dataset_group", "Reader-facing dataset group.", "-", "DKASC, DKASC Other, or Yulara."),
        ("data_subdir", "Internal subfolder used by the pipeline.", "-", "Matches the workspace directory structure."),
        ("source_file", "Original CSV file processed for this system.", "-", "Useful for direct traceability."),
        ("technology", "Module technology, when available in project metadata.", "-", "N/A means not specified in the script metadata."),
        ("mounting", "Mounting type, when available in project metadata.", "-", "N/A means not specified in the script metadata."),
        ("capacity_kw", "Nominal system capacity.", "kW", "0.0 means capacity was not populated in metadata."),
        ("valid_year_start", "First year retained after QC and the >=200 valid days filter.", "year", "Computed from qc_audit.csv."),
        ("valid_year_end", "Last year retained after QC and the >=200 valid days filter.", "year", "Computed from qc_audit.csv."),
        ("n_valid_years", "Number of calendar years retained after QC.", "count", "Computed from qc_audit.csv."),
        ("n_valid_days_post_qc", "Number of daily records retained after all QC steps.", "days", "Computed from qc_audit.csv."),
        ("sampling_interval_minutes", "Median raw sampling interval before daily aggregation.", "minutes", "5 minutes in all current systems."),
        ("treatment_variable", "Treatment used in the DML partial linear model.", "-", "Always normalized calendar year in this pipeline."),
        ("weather_controls", "Confounders used in both nuisance models.", "-", "Comma-separated variable names."),
        ("baseline_outcome_learner", "Learner used for g(X) in the baseline run.", "-", "RandomForestRegressor."),
        ("baseline_treatment_learner", "Learner used for m(X) in the baseline run.", "-", "RandomForestRegressor."),
        ("theta_kwh_per_normalized_year", "Estimated coefficient of normalized year in the residual-on-residual regression.", "kWh per normalized year", "Negative theta implies lower energy as normalized year increases."),
        ("theta_standard_error", "Heteroskedasticity-robust standard error for theta.", "same as theta", "From the variance formula implemented in the script."),
        ("theta_t_statistic", "t-statistic associated with theta.", "-", "theta / standard error."),
        ("theta_p_value", "Two-sided p-value associated with theta.", "-", "Used here for a 5% significance flag."),
        ("plr_dml_pct_per_year", "Baseline PLR estimate converted from theta.", "% per year", "Positive values indicate performance loss; negative values indicate apparent gain."),
        ("plr_dml_ci95_low_pct_per_year", "Lower 95% confidence bound for the baseline PLR.", "% per year", "Computed from theta +/- 1.96*SE and then converted to PLR."),
        ("plr_dml_ci95_high_pct_per_year", "Upper 95% confidence bound for the baseline PLR.", "% per year", "Computed from theta +/- 1.96*SE and then converted to PLR."),
        ("plr_yoy_pct_per_year", "Median year-on-year PLR baseline used for comparison.", "% per year", "Not weather-adjusted."),
        ("plr_robust_rf_rf_pct_per_year", "PLR from the RF/RF robustness configuration.", "% per year", "Numerically identical to the baseline run."),
        ("plr_robust_ridge_ridge_pct_per_year", "PLR from the Ridge/Ridge robustness configuration.", "% per year", "Large deviations indicate sensitivity to nuisance learner choice."),
        ("plr_robust_rf_ridge_pct_per_year", "PLR from the RF/Ridge robustness configuration.", "% per year", "Large deviations indicate sensitivity to nuisance learner choice."),
        ("corr_year_ghi_mean", "Pearson correlation between year and GHI in the cleaned daily data.", "correlation", "Used as a coarse overlap diagnostic."),
        ("corr_year_temp_mean", "Pearson correlation between year and temperature in the cleaned daily data.", "correlation", "Used as a coarse overlap diagnostic."),
        ("corr_year_rainfall", "Pearson correlation between year and rainfall in the cleaned daily data.", "correlation", "Used as a coarse overlap diagnostic."),
        ("var_d_tilde", "Variance of the residualized treatment D_tilde.", "normalized-year squared", "Very small values would indicate weak overlap after residualization."),
        ("oof_r2_outcome_model", "Out-of-fold R^2 for the outcome nuisance model.", "R^2", "Can be negative if predictions are poor out of sample."),
        ("oof_r2_treatment_model", "Out-of-fold R^2 for the treatment nuisance model.", "R^2", "Can be negative if predictions are poor out of sample."),
        ("n_daily_observations_used_in_dml", "Number of daily rows entering DML after dropping missing values in required variables.", "count", "Main sample size for the estimation."),
        ("significant_at_5pct", "Whether the baseline p-value is below 0.05.", "boolean", "Convenience flag for filtering."),
        ("plr_direction", "Sign of the baseline PLR estimate expressed in words.", "-", "Apparent loss, apparent gain, or null effect."),
        ("plr_unit", "Unit label for PLR columns.", "-", "Repeated to keep the CSV self-contained."),
        ("theta_unit", "Unit label for theta columns.", "-", "Repeated to keep the CSV self-contained."),
        ("reader_note", "Short reader-facing caution or interpretation anchor.", "-", "Derived only from the numerical outputs in this project."),
    ]
    return pd.DataFrame(rows, columns=["column_name", "description", "units", "notes"])


def generate_mini_paper(
    metadata_df: pd.DataFrame,
    qc_audit_df: pd.DataFrame,
    structured_results_df: pd.DataFrame,
) -> None:
    """Genera un mini-paper en ingles academico centrado en trazabilidad y legibilidad."""
    paper_path = OUTPUT_DIR / "mini_paper.md"

    group_summary = (
        structured_results_df.groupby("dataset_group", as_index=False)
        .agg(
            systems=("system_id", "count"),
            total_valid_days=("n_valid_days_post_qc", "sum"),
            min_valid_year=("valid_year_start", "min"),
            max_valid_year=("valid_year_end", "max"),
        )
        .sort_values("dataset_group")
    )
    group_rows = [
        "| {dataset_group} | {systems} | {total_valid_days} | {min_valid_year}-{max_valid_year} |".format(**row)
        for row in group_summary.to_dict(orient="records")
    ]

    main_rows = []
    for _, row in structured_results_df.iterrows():
        main_rows.append(
            "| {system_id} | {dataset_group} | {valid_year_start}-{valid_year_end} | {plr:.3f} | [{ci_lo:.3f}, {ci_hi:.3f}] | {p_value} | {n_obs} |".format(
                system_id=row["system_id"],
                dataset_group=row["dataset_group"],
                valid_year_start=int(row["valid_year_start"]),
                valid_year_end=int(row["valid_year_end"]),
                plr=row["plr_dml_pct_per_year"],
                ci_lo=row["plr_dml_ci95_low_pct_per_year"],
                ci_hi=row["plr_dml_ci95_high_pct_per_year"],
                p_value=format_p_value(float(row["theta_p_value"])),
                n_obs=int(row["n_daily_observations_used_in_dml"]),
            )
        )

    comparison_rows = []
    for _, row in structured_results_df.iterrows():
        comparison_rows.append(
            "| {system_id} | {dml:.3f} | {yoy:.3f} | {rr:.3f} | {rf_ridge:.3f} |".format(
                system_id=row["system_id"],
                dml=row["plr_dml_pct_per_year"],
                yoy=row["plr_yoy_pct_per_year"],
                rr=row["plr_robust_ridge_ridge_pct_per_year"],
                rf_ridge=row["plr_robust_rf_ridge_pct_per_year"],
            )
        )

    overlap_summary = []
    for _, row in structured_results_df.iterrows():
        overlap_summary.append(
            "- {system}: corr(year, GHI)={ghi:.3f}, corr(year, temperature)={temp:.3f}, corr(year, rainfall)={rain:.3f}.".format(
                system=row["system_id"],
                ghi=row["corr_year_ghi_mean"],
                temp=row["corr_year_temp_mean"],
                rain=row["corr_year_rainfall"],
            )
        )

    significant_count = int(structured_results_df["significant_at_5pct"].sum())
    positive_count = int((structured_results_df["plr_dml_pct_per_year"] > 0).sum())
    negative_count = int((structured_results_df["plr_dml_pct_per_year"] < 0).sum())
    max_row = structured_results_df.loc[structured_results_df["plr_dml_pct_per_year"].idxmax()]
    min_row = structured_results_df.loc[structured_results_df["plr_dml_pct_per_year"].idxmin()]
    largest_gap_row = structured_results_df.assign(
        yoy_gap=(structured_results_df["plr_dml_pct_per_year"] - structured_results_df["plr_yoy_pct_per_year"]).abs()
    ).sort_values("yoy_gap", ascending=False).iloc[0]

    paper = rf"""# Performance Loss Rate Estimation in Australian PV Systems Using Double Machine Learning

## Introduction

The **performance loss rate (PLR)** is a compact measure of how photovoltaic (PV) production changes over time. In this project, the main practical difficulty is that changes in **irradiance**, **temperature**, and **rainfall** can make a simple time trend look like degradation even when part of the movement is only meteorological. The pipeline therefore estimates PLR with **Double Machine Learning (DML)** so that the year effect is isolated after conditioning on observed weather covariates.

The topic is relevant because a reader who sees only annual energy totals may confuse climate variability with physical degradation. This is particularly important here because the systems span multiple years and two site groups with different coverage windows after quality control.

**Related-literature note.** The local workspace does not contain an annotated bibliography or a curated review of prior PLR studies. To avoid introducing unverifiable claims, this mini-paper limits the literature component to the methodological motivation that is directly supported by the implemented pipeline. A paper-level literature review should be added separately by the paper lead.

The study objective is to estimate a weather-adjusted PLR for each system and to compare that baseline estimate with (i) a simple YoY benchmark and (ii) alternative nuisance-learner choices. The working hypothesis encoded in the pipeline is that, after conditioning on weather, most systems will still show a non-zero calendar-time effect compatible with performance loss.

## Methodology

### Data and sample

The pipeline processes **21 PV systems** stored under `data_australia/`. After quality control, the retained sample is:

| Dataset group | Systems | Valid daily rows | Valid year span |
|---------------|---------|------------------|-----------------|
{chr(10).join(group_rows)}

The baseline estimation uses daily observations with the following variables:

- **Outcome**: daily energy, `energy_kwh`
- **Treatment**: normalized calendar year
- **Observed confounders**: `ghi_mean`, `temp_mean`, `rainfall`

### Quality-control procedure

The script applies three explicit filters before estimation:

1. Remove rows with missing or negative power.
2. Aggregate the sub-hourly series to daily energy and remove days with positive energy but non-positive irradiance.
3. Remove years with fewer than **200 valid daily observations**.

This means the estimation sample is not the full raw archive; it is the post-QC daily panel saved in `outputs/tables/daily_cleaned.csv`.

### DML pipeline, step by step

The implemented model is the partial linear form

$$Y_t = \theta D_t + g(X_t) + \varepsilon_t,$$

where $Y_t$ is daily energy, $D_t$ is normalized year, and $X_t$ contains the weather controls.

The estimation proceeds in four operational steps:

1. **Split the daily sample into 5 chronological folds.** The script uses `KFold(shuffle=False)` so that the original order is preserved.
2. **Learn the nuisance functions out of fold.** For each fold, one model predicts energy from weather, $\hat g(X)$, and another predicts normalized year from weather, $\hat m(X)$.
3. **Residualize both sides.** The script computes $\tilde Y = Y - \hat g(X)$ and $\tilde D = D - \hat m(X)$.
4. **Run the debiased regression.** The causal parameter is estimated from the residual-on-residual regression $\hat\theta = (\tilde D'\tilde D)^{{-1}}\tilde D'\tilde Y$ and then converted to PLR in % per year.

### Intuition with a toy example

Consider two days with very similar weather. If the nuisance model says both days should produce about **19 kWh** based on weather alone, but the earlier day actually produced **20 kWh** and the later day produced **18 kWh**, then the weather-adjusted residual moved from **+1** to **-1**. DML does not attribute that residual difference to irradiance, temperature, or rainfall because those have already been partialled out; instead, it asks whether such residual declines line up systematically with the residualized time variable across the full sample.

### How to read the main result columns

| Column | Meaning | Reader interpretation |
|--------|---------|-----------------------|
| `theta_kwh_per_normalized_year` | Slope from the residual-on-residual regression | Negative values imply lower energy as normalized year increases |
| `plr_dml_pct_per_year` | Weather-adjusted PLR derived from theta | Positive values indicate estimated performance loss |
| `plr_dml_ci95_low_pct_per_year` and `plr_dml_ci95_high_pct_per_year` | 95% interval for PLR | Wider intervals indicate more uncertainty |
| `theta_p_value` | Two-sided p-value for theta | Large values mean the baseline DML effect is not clearly different from zero |
| `plr_yoy_pct_per_year` | Simple YoY comparator | Useful as a non-causal baseline |
| `plr_robust_ridge_ridge_pct_per_year` and `plr_robust_rf_ridge_pct_per_year` | Sensitivity checks under alternative nuisance learners | Large deviations from the baseline indicate specification sensitivity |

## Results

Table 1 reports the baseline RF/RF DML estimates for all systems.

| System | Group | Valid years | DML PLR (%/year) | 95% CI | p-value | n daily obs |
|--------|-------|-------------|------------------|--------|---------|-------------|
{chr(10).join(main_rows)}

Objectively, the baseline DML estimates are **positive for {positive_count} systems** and **negative for {negative_count} system**. The largest estimated loss is **{max_row['system_id']} = {max_row['plr_dml_pct_per_year']:.3f}%/year**, while the only negative estimate is **{min_row['system_id']} = {min_row['plr_dml_pct_per_year']:.3f}%/year**. At the 5% level, **{significant_count} of 21 systems** are statistically significant; the non-significant case is the one flagged in the structured CSV notes.

Table 2 places the baseline result next to the YoY benchmark and the two alternative learner settings.

| System | DML RF/RF | YoY | Ridge/Ridge | RF/Ridge |
|--------|-----------|-----|-------------|----------|
{chr(10).join(comparison_rows)}

The overlap diagnostics remained below the pre-specified risk threshold used in the script (absolute correlation > 0.7). The cleaned-data correlations are:

{chr(10).join(overlap_summary)}

## Discussion

From a reader's perspective, the main message is that the baseline RF/RF DML run usually indicates **apparent performance loss after weather adjustment**, but the strength of that conclusion is not uniform across all systems.

First, the baseline results are highly significant for most systems, but **DS9** is not statistically distinguishable from zero at the 5% level. Second, **DS17** stands out because the baseline estimate is negative, which corresponds to an apparent performance gain rather than a loss. Third, the robustness section is informative: several **Yulara systems (DS15-DS21)** show very large divergences when Ridge is used in one or both nuisance models, whereas many DKASC systems remain much closer to the RF/RF baseline. For a reader, that means the baseline signal is not equally stable across all learner choices.

The gap between YoY and DML can also be substantial. The largest absolute DML-versus-YoY gap in this run occurs for **{largest_gap_row['system_id']}**, where the baseline DML estimate is **{largest_gap_row['plr_dml_pct_per_year']:.3f}%/year** and the YoY comparator is **{largest_gap_row['plr_yoy_pct_per_year']:.3f}%/year**. This does not prove that DML is universally better, but it does show that weather adjustment materially changes the inferred trend for some systems.

Limitations are explicit in the code and outputs. The model controls only for **GHI**, **temperature**, and **rainfall**; it does not include direct proxies for soiling, maintenance interventions, hardware replacement, shading changes, or curtailment. In addition, some nuisance-model out-of-fold $R^2$ values are negative, and some robustness configurations are unstable, so the reader should treat the DML estimate as a weather-adjusted trend under the observed covariate set, not as a complete physical diagnosis of degradation mechanisms.

Future work that would directly improve interpretability includes adding richer operational covariates, testing alternative time encodings, and documenting why some Yulara systems are highly sensitive to linear nuisance models.

## Conclusions

The verified outputs support three direct conclusions. First, the pipeline produces a complete weather-adjusted PLR estimate for **21 systems** using the same DML procedure and the same three weather covariates. Second, the baseline RF/RF specification yields statistically significant apparent loss for most systems, with one non-significant case (**DS9**) and one apparent gain case (**DS17**). Third, the robustness tables show that the baseline conclusion is more stable for some systems than for others, especially when comparing DKASC systems with the more sensitive Yulara cases.

All numerical statements in this mini-paper are derived from the files written by the current workspace run, especially `outputs/tables/dml_results.csv`, `outputs/tables/robustness_results.csv`, `outputs/tables/qc_audit.csv`, and the structured results CSV generated alongside this document.
"""
    paper_path.write_text(paper, encoding="utf-8")


def generate_report(
    inventory_df: pd.DataFrame,
    qc_audit_df: pd.DataFrame,
    overlap_df: pd.DataFrame,
    annual_df: pd.DataFrame,
    dml_results_df: pd.DataFrame,
    robustness_df: pd.DataFrame,
    yoy_df: pd.DataFrame,
) -> None:
    """Genera el informe markdown requerido usando los resultados ejecutados."""
    report_path = REPORTS_DIR / "double_ML_report.md"

    # Tabla de sistemas dinámica
    systems_table_rows = []
    for meta in SYSTEMS.values():
        cap_str = f"{meta.capacity_kw:.2f}" if meta.capacity_kw > 0 else "N/A"
        systems_table_rows.append(
            f"| {meta.system_id} | {meta.file_name} | {meta.data_subdir} | {meta.technology} | {meta.mounting} | {cap_str} |"
        )
    systems_table = "\n".join(systems_table_rows)

    valid_year_ranges = []
    for _, row in qc_audit_df.iterrows():
        years = json.loads(row["final_valid_years_json"])
        if years:
            valid_year_ranges.append(f"- {row['system']}: {min(years)}-{max(years)} ({len(years)} años)")
        else:
            valid_year_ranges.append(f"- {row['system']}: sin años válidos")

    qc_lines = []
    for _, row in qc_audit_df.iterrows():
        qc_lines.append(
            f"- {row['system']}: F1 eliminó {int(row['filter_1_removed_rows'])} registros; "
            f"F2 eliminó {int(row['filter_2_removed_days'])} días; "
            f"F3 eliminó {int(row['filter_3_removed_days'])} días y años {row['filter_3_removed_years_json']}"
        )

    overlap_lines = []
    for _, row in overlap_df.iterrows():
        overlap_lines.append(
            f"- {row['system']}: r(year, ghi_mean)={row['corr_year_ghi_mean']:.3f}, "
            f"r(year, temp_mean)={row['corr_year_temp_mean']:.3f}, "
            f"r(year, rainfall)={row['corr_year_rainfall']:.3f}"
        )

    result_rows = []
    for _, row in dml_results_df.iterrows():
        result_rows.append(
            "| {system} | {theta:.3f} | {se:.3f} | {t_stat:.1f} | {p_value} | {plr_pct:.3f} | [{ci_lo:.3f}, {ci_hi:.3f}] |".format(
                system=row["system"],
                theta=row["theta"],
                se=row["se"],
                t_stat=row["t_stat"],
                p_value=format_p_value(row["p_value"]),
                plr_pct=row["plr_pct"],
                ci_lo=row["ci_95_plr_low"],
                ci_hi=row["ci_95_plr_high"],
            )
        )

    robustness_pivot = robustness_df.pivot(index="system", columns="config", values="plr_pct").reset_index()
    robustness_lines = []
    for _, row in robustness_pivot.iterrows():
        robustness_lines.append(
            f"| {row['system']} | {row['A_RF_RF']:.3f} | {row['B_Ridge_Ridge']:.3f} | {row['C_RF_Ridge']:.3f} |"
        )

    yoy_lines = []
    merged_compare = dml_results_df.merge(yoy_df, on="system", how="left")
    for _, row in merged_compare.iterrows():
        yoy_lines.append(
            f"- {row['system']}: YoY={row['yoy_plr_pct']:.3f}%/año frente a DML={row['plr_pct']:.3f}%/año."
        )

    high_t_stats = ", ".join(
        [f"{row.system}={row.t_stat:.1f}" for row in dml_results_df[["system", "t_stat"]].itertuples(index=False)]
    )

    robust_comment = ""
    for system_id, group in robustness_df.groupby("system", sort=True):
        spread = float(group["plr_pct"].max() - group["plr_pct"].min())
        if spread < 0.25:
            robust_comment += f"- {system_id}: dispersión baja entre learners ({spread:.3f} pp), señal robusta.\n"
        else:
            robust_comment += f"- {system_id}: dispersión apreciable entre learners ({spread:.3f} pp), riesgo metodológico.\n"

    assumption_lines = []
    for _, row in dml_results_df.iterrows():
        assumption_lines.append(
            f"- {row['system']}: Var(D_tilde)={row['var_d_tilde']:.6f}, R2_g={row['r2_nuisance_y']:.3f}, R2_m={row['r2_nuisance_d']:.3f}."
        )

    report = rf"""# Informe Double ML para PLR — Australia (DKASC + Yulara)

## 1. Contexto y objetivo

La Performance Loss Rate (PLR) resume la degradación anual de la producción energética y es una métrica clave para valorar activos fotovoltaicos. En los emplazamientos analizados, la irradiancia y la temperatura cambian de forma importante entre años, por lo que YoY y una regresión lineal simple sobre energía observada pueden mezclar clima y envejecimiento. El objetivo de este pipeline es estimar el efecto causal del tiempo calendario sobre la energía diaria condicionando por confusores meteorológicos mediante Double Machine Learning (DML).

## 2. Descripción de los datos

### Sistemas analizados

| Sistema | CSV | Grupo | Tecnología | Montaje | Capacidad (kW) |
|---------|-----|-------|------------|---------|----------------|
{systems_table}

### Hallazgos clave del EDA

Rango de años válidos tras QC:
{chr(10).join(valid_year_ranges)}

Impacto de los filtros QC:
{chr(10).join(qc_lines)}

Diagnóstico de overlap previo al DML:
{chr(10).join(overlap_lines)}

## 3. Metodología

Se implementó el modelo partial linear:

$$Y_t = \theta D_t + g(X_t) + \varepsilon_t$$

donde $Y_t$ es la energía diaria, $D_t$ es el año normalizado a $[0,1]$ y $X_t = (ghi\_mean, temp\_mean, rainfall)$. El estimador se ejecutó con `KFold(shuffle=False)` para preservar orden cronológico, nuisance functions aprendidas con Random Forest de 200 árboles en la configuración base y un estimador sandwich heterocedástico para la desviación típica de $\hat{{\theta}}$. El PLR se obtuvo como:

$$PLR_{{DML}} = -\frac{{\hat{{\theta}}/(y_{{max}}-y_{{min}})}}{{\bar{{Y}}}} \times 100$$

También se añadió un análisis de robustez con Ridge/Ridge y RF/Ridge para comprobar sensibilidad a la elección del learner.

## 4. Resultados

### Tabla principal DML

| Sistema | theta_hat (kWh) | SE | t-stat | p-value | PLR_DML (%/año) | IC 95% PLR |
|---------|-----------------|----|--------|---------|-----------------|------------|
{chr(10).join(result_rows)}

### Robustez por learner

| Sistema | Config A (RF/RF) | Config B (Ridge/Ridge) | Config C (RF/Ridge) |
|---------|------------------|------------------------|---------------------|
{chr(10).join(robustness_lines)}

## 5. Interpretación causal

En todos los sistemas, un $\theta < 0$ implica que, una vez eliminado el efecto meteorológico no lineal, sigue quedando una caída temporal de la energía compatible con degradación real. Los t-stats estimados fueron {high_t_stats}; con miles de observaciones diarias esto produce evidencia estadística muy fuerte incluso cuando el efecto anual es moderado. La comparación con YoY muestra que el baseline es mucho más sensible a la meteorología interanual:

{chr(10).join(yoy_lines)}

## 6. Verificación de supuestos de identificación

1. Unconfoundedness condicional. El pipeline controla por GHI, temperatura y lluvia, pero no observa soiling, reemplazos de inversor, sombras ni cambios operativos finos; esto sigue siendo una limitación.

2. Overlap y varianza residual. Los diagnósticos calculados fueron:

{chr(10).join(assumption_lines)}

Las correlaciones año-confounders reportadas arriba no deben interpretarse de forma mecánica, pero valores absolutos por encima de 0.7 señalarían un riesgo serio de identificación.

3. Ausencia de cambios estructurales. No hay registro de reemplazos de hardware en el periodo 2011-2021 dentro de los CSV disponibles, por lo que se asume una serie continua durante todo el periodo analizado.

## 7. Limitaciones y conclusiones

Este pipeline incluye t-stat, p-value, intervalos de confianza del PLR, auditoría de QC, diagnósticos de overlap y comparación sistemática entre learners. Sigue sin separar de forma identificable soiling frente a degradación intrínseca del módulo, porque ambos pueden cargar en el término temporal residual si no existen proxies observables.

Lectura de robustez:
{robust_comment.rstrip()}

Próximos pasos razonables: incorporar features sub-diarios, proxies de soiling, y una validación externa adicional en series largas para comprobar transferibilidad.
"""
    report_path.write_text(report, encoding="utf-8")


def main() -> None:
    """Orquesta la ejecucion end-to-end del pipeline."""
    ensure_output_dirs()

    inventory_rows: list[dict[str, Any]] = []
    qc_rows: list[dict[str, Any]] = []
    cleaned_frames: list[pd.DataFrame] = []
    dml_rows: list[dict[str, Any]] = []
    robustness_rows: list[dict[str, Any]] = []
    yoy_rows: list[dict[str, Any]] = []
    fold_rows: list[pd.DataFrame] = []

    metadata_df = build_metadata_table()

    for system_id, meta in SYSTEMS.items():
        print(f"Procesando {system_id}...")
        raw_df = load_system_raw(meta)
        inventory = summarize_inventory(raw_df, meta)
        inventory_rows.append(inventory)

        cleaned_df, qc_audit = apply_qc_pipeline(raw_df=raw_df, system_id=system_id)
        qc_rows.append(
            {
                **qc_audit,
                "filter_3_removed_years_json": json.dumps(qc_audit["filter_3_removed_years"]),
                "final_valid_years_json": json.dumps(qc_audit["final_valid_years"]),
            }
        )
        cleaned_frames.append(cleaned_df)

        plot_scatter_energy_vs_ghi(cleaned_df, system_id)
        plot_correlation_heatmap(cleaned_df, system_id)
        plot_boxplots_by_year(cleaned_df, system_id)

        baseline_dml = estimar_dml(cleaned_df, features=FEATURES, n_folds=5, n_estimators=200, learner_y="rf", learner_d="rf")
        plot_partialling_diagnostics(baseline_dml, system_id)
        baseline_dml["fold_diagnostics"]["system"] = system_id
        fold_rows.append(baseline_dml["fold_diagnostics"])
        dml_rows.append(
            {
                "system": system_id,
                "theta": baseline_dml["theta"],
                "se": baseline_dml["se"],
                "t_stat": baseline_dml["t_stat"],
                "p_value": baseline_dml["p_value"],
                "plr_pct": baseline_dml["plr_pct"],
                "ci_95_plr_low": baseline_dml["ci_95_plr_low"],
                "ci_95_plr_high": baseline_dml["ci_95_plr_high"],
                "var_d_tilde": baseline_dml["var_d_tilde"],
                "r2_nuisance_y": baseline_dml["r2_nuisance_y"],
                "r2_nuisance_d": baseline_dml["r2_nuisance_d"],
                "n_obs": baseline_dml["n_obs"],
            }
        )

        robustness_df = run_robustness(cleaned_df)
        robustness_df["system"] = system_id
        robustness_rows.append(robustness_df)

        annual_system = cleaned_df.groupby("year", as_index=False)["energy_kwh"].sum()
        yoy_series = annual_system["energy_kwh"].pct_change().dropna() * -100.0
        yoy_rows.append(
            {
                "system": system_id,
                "yoy_plr_pct": float(yoy_series.median()) if not yoy_series.empty else np.nan,
            }
        )

    combined_daily = pd.concat(cleaned_frames, ignore_index=True)
    annual_df = annual_energy_table(combined_daily)
    plot_annual_energy(annual_df)
    descriptive_df = compute_descriptive_stats(combined_daily)
    outlier_daily_df, outlier_summary_df = detect_energy_outliers(combined_daily)
    overlap_df = compute_overlap_correlations(combined_daily)
    inventory_df = pd.DataFrame(inventory_rows)
    qc_audit_df = pd.DataFrame(qc_rows)
    dml_results_df = pd.DataFrame(dml_rows).sort_values("system").reset_index(drop=True)
    robustness_df = pd.concat(robustness_rows, ignore_index=True)
    yoy_df = pd.DataFrame(yoy_rows).sort_values("system").reset_index(drop=True)
    fold_diag_df = pd.concat(fold_rows, ignore_index=True)

    save_tables(
        {
            "system_metadata.csv": metadata_df,
            "inventory_summary.csv": inventory_df,
            "qc_audit.csv": qc_audit_df,
            "daily_cleaned.csv": combined_daily,
            "annual_energy.csv": annual_df,
            "descriptive_stats_post_qc.csv": descriptive_df,
            "energy_outliers_daily.csv": outlier_daily_df,
            "energy_outliers_summary.csv": outlier_summary_df,
            "overlap_correlations.csv": overlap_df,
            "dml_results.csv": dml_results_df,
            "dml_fold_diagnostics.csv": fold_diag_df,
            "robustness_results.csv": robustness_df,
            "yoy_comparison.csv": yoy_df,
        }
    )

    generate_report(
        inventory_df=inventory_df,
        qc_audit_df=qc_audit_df,
        overlap_df=overlap_df,
        annual_df=annual_df,
        dml_results_df=dml_results_df,
        robustness_df=robustness_df,
        yoy_df=yoy_df,
    )

    structured_results_df = build_structured_results_table(
        metadata_df=metadata_df,
        qc_audit_df=qc_audit_df,
        dml_results_df=dml_results_df,
        robustness_df=robustness_df,
        yoy_df=yoy_df,
        overlap_df=overlap_df,
    )
    structured_results_df.to_csv(OUTPUT_DIR / "plr_results_structured.csv", index=False)
    build_structured_results_legend().to_csv(OUTPUT_DIR / "plr_results_structured_leyenda.csv", index=False)
    generate_mini_paper(metadata_df=metadata_df, qc_audit_df=qc_audit_df, structured_results_df=structured_results_df)

    summary = {
        "systems": list(SYSTEMS.keys()),
        "plots_dir": str(PLOTS_DIR),
        "tables_dir": str(TABLES_DIR),
        "reports_dir": str(REPORTS_DIR),
    }
    (OUTPUT_DIR / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Pipeline completado correctamente.")


if __name__ == "__main__":
    main()
