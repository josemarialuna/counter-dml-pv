"""Base de ejecución de la revisión: reproduce la especificación enviada y lee sus salidas.

Importa las funciones de ``soco_pv.double_ml.pipeline`` sin modificarlas.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold

from soco_pv.double_ml import pipeline

CARPETA_BASE = pipeline.PROJECT_ROOT / "revision_igpl" / "resultados" / "wp0_base"

# Configuraciones enviadas (mismo orden y nombres que run_robustness).
CONFIGURACIONES: dict[str, tuple[str, str]] = {
    "A_RF_RF": ("rf", "rf"),
    "B_Ridge_Ridge": ("ridge", "ridge"),
    "C_RF_Ridge": ("rf", "ridge"),
}


def cargar_panel_enviado(system_id: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Lee los datos de cinco minutos del sistema y devuelve (panel diario enviado, auditoría QC)."""
    meta = pipeline.SYSTEMS[system_id]
    raw_df = pipeline.load_system_raw(meta)
    return pipeline.apply_qc_pipeline(raw_df, system_id)


def asignar_pliegues(diagnostics_df: pd.DataFrame, fold_diagnostics: pd.DataFrame, n_folds: int = 5) -> pd.Series:
    """Reconstruye el pliegue de cada fila (KFold sin barajar) y lo valida con fold_diagnostics.

    Lanza ValueError si n_test o var_d_tilde por pliegue no coinciden.
    """
    pliegue = np.zeros(len(diagnostics_df), dtype=int)
    d_tilde = diagnostics_df["D_tilde"].to_numpy(dtype=float)
    splitter = KFold(n_splits=n_folds, shuffle=False)
    for fold_id, (_, test_idx) in enumerate(splitter.split(d_tilde), start=1):
        pliegue[test_idx] = fold_id
        ref = fold_diagnostics.loc[fold_diagnostics["fold"] == fold_id].iloc[0]
        var = float(np.var(d_tilde[test_idx], ddof=1)) if len(test_idx) > 1 else 0.0
        if int(ref["n_test"]) != len(test_idx) or not np.isclose(var, ref["var_d_tilde"], rtol=1e-12, atol=0.0):
            raise ValueError(
                f"La reconstrucción del pliegue {fold_id} no coincide: n_test {len(test_idx)} vs "
                f"{ref['n_test']}, var_d_tilde {var} vs {ref['var_d_tilde']}"
            )
    return pd.Series(pliegue, index=diagnostics_df.index, name="fold")


def ejecutar_configuracion(daily: pd.DataFrame, config: str) -> dict[str, Any]:
    """Ejecuta estimar_dml con una configuración enviada y añade la columna ``fold`` a diagnostics_df."""
    learner_y, learner_d = CONFIGURACIONES[config]
    resultado = pipeline.estimar_dml(
        daily,
        features=pipeline.FEATURES,
        n_folds=5,
        n_estimators=200,
        learner_y=learner_y,
        learner_d=learner_d,
    )
    diag = resultado["diagnostics_df"]
    diag["fold"] = asignar_pliegues(diag, resultado["fold_diagnostics"])
    return resultado


def resumen_pliegues(system_id: str, config: str, resultado: dict[str, Any]) -> pd.DataFrame:
    """Una fila por pliegue: tamaños, fechas, años naturales y varianza de D_tilde."""
    diag = resultado["diagnostics_df"]
    filas = []
    for _, f in resultado["fold_diagnostics"].iterrows():
        bloque = diag[diag["fold"] == int(f["fold"])]
        filas.append(
            {
                "system": system_id,
                "config": config,
                "fold": int(f["fold"]),
                "n_train": int(f["n_train"]),
                "n_test": int(f["n_test"]),
                "fecha_min_test": bloque["date"].min(),
                "fecha_max_test": bloque["date"].max(),
                "anios_test": "|".join(str(a) for a in sorted(bloque["year"].unique())),
                "var_d_tilde": float(f["var_d_tilde"]),
            }
        )
    return pd.DataFrame(filas)


def leer_panel_diario(system_id: str, carpeta: Path | str = CARPETA_BASE) -> pd.DataFrame:
    """Lee el panel diario enviado guardado (sin reajustar)."""
    ruta = Path(carpeta) / "enviada" / "panel_diario" / f"{system_id}.csv"
    return pd.read_csv(ruta, parse_dates=["date"], float_precision="round_trip")


def leer_predicciones(system_id: str, config: str = "A_RF_RF", carpeta: Path | str = CARPETA_BASE) -> pd.DataFrame:
    """Lee diagnostics_df + fold de un sistema y configuración guardados."""
    ruta = Path(carpeta) / "enviada" / "predicciones" / f"{system_id}__{config}.csv"
    return pd.read_csv(ruta, parse_dates=["date"], float_precision="round_trip")

