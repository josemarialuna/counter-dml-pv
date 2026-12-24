"""Especificaciones de la revisión (WP1): filtro de rango físico y meteorología diaria de todas las filas.

No modifica ``soco_pv.double_ml.pipeline``: lo importa. Hay tres especificaciones con nombre:

- ``enviada``: ``load_system_raw`` + ``apply_qc_pipeline`` sin cambios.
- ``filtrada``: la enviada con un filtro de rango físico sobre cada lectura de irradiancia, temperatura y lluvia.
- ``revisada`` (principal): la filtrada con la meteorología diaria promediada sobre todas las filas del día
  (la enviada y la filtrada solo promedian las filas con potencia no negativa).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from soco_pv.double_ml import pipeline
from soco_pv.revision import base

CARPETA_WP1 = pipeline.PROJECT_ROOT / "revision_igpl" / "resultados" / "wp1_auditoria"

# Rangos físicos fijados de antemano (plan, «Parámetros fijados de antemano»), por columna original del CSV.
RANGOS_ORIGINALES: dict[str, tuple[float, float]] = {
    "Global_Horizontal_Radiation": (-20.0, 2000.0),
    "Diffuse_Horizontal_Radiation": (-20.0, 2000.0),
    "Radiation_Global_Tilted": (-20.0, 2000.0),
    "Radiation_Diffuse_Tilted": (-20.0, 2000.0),
    "Pyranometer_1": (-20.0, 2000.0),
    "Weather_Temperature_Celsius": (-30.0, 60.0),
    "Weather_Daily_Rainfall": (0.0, 500.0),
    "Wind_Speed": (0.0, 100.0),
    "Max_Wind_Speed": (0.0, 100.0),
    "Weather_Relative_Humidity": (0.0, 105.0),
}

# Columnas que usa el pipeline, con el nombre estándar de ``load_system_raw``.
_INVERSO = {orig: nuevo for orig, nuevo in pipeline.RAW_COLUMN_MAP.items()}
RANGOS_PIPELINE: dict[str, tuple[float, float]] = {
    _INVERSO[orig]: rango for orig, rango in RANGOS_ORIGINALES.items() if orig in _INVERSO
}  # ghi_wm2, temp_c, rainfall_mm

VARIANTES = ("filtrada_mismas_fechas", "revisada_mismas_fechas", "revisada_lluvia_max")
ESPECIFICACIONES = ("enviada", "filtrada", "filtrada_mismas_fechas", "revisada", "revisada_mismas_fechas", "revisada_lluvia_max")
ESPECIFICACIONES_PRINCIPALES = ("enviada", "filtrada", "revisada")
METEO = ("potencia_valida", "todas_filas")
UMBRALES_MIN_DIAS = (150, 200, 250, 300)
VENTANA = (2011, 2021)


def fuera_de_rango(serie: pd.Series, rango: tuple[float, float]) -> pd.Series:
    """Máscara de lecturas no ausentes fuera de [min, max]."""
    return serie.notna() & ((serie < rango[0]) | (serie > rango[1]))


def filtrar_lecturas(
    raw_df: pd.DataFrame,
    rangos: dict[str, tuple[float, float]] | None = None,
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """Pasa a ausente cada lectura fuera de rango; conserva la fila y las demás variables.

    Devuelve (copia filtrada, recuento por columna). El recuento tiene ``n_fuera`` (todas las
    filas) y ``n_fuera_potencia_valida_2011_2021`` (filas con ``power_kw`` no ausente y ``>= 0``
    entre 2011 y 2021). Con ``rangos=None`` usa ``RANGOS_PIPELINE`` (la potencia no se toca).
    """
    rangos = RANGOS_PIPELINE if rangos is None else rangos
    filtrado = raw_df.copy()
    valida = raw_df["power_kw"].notna() & (raw_df["power_kw"] >= 0)
    anio = raw_df["datetime"].dt.year
    en_ventana = (anio >= VENTANA[0]) & (anio <= VENTANA[1])
    recuento: dict[str, dict[str, int]] = {}
    for col, rango in rangos.items():
        mascara = fuera_de_rango(raw_df[col], rango)
        recuento[col] = {
            "n_fuera": int(mascara.sum()),
            "n_fuera_potencia_valida_2011_2021": int((mascara & valida & en_ventana).sum()),
        }
        filtrado.loc[mascara, col] = np.nan
    return filtrado, recuento


def construir_panel(
    raw_df: pd.DataFrame, system_id: str, min_dias_anio: int = 200, meteo: str = "potencia_valida"
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Reimplementación de ``pipeline.apply_qc_pipeline`` con el mínimo de días por año y la meteorología parametrizados.

    Con los valores por defecto (``min_dias_anio=200``, ``meteo="potencia_valida"``) devuelve exactamente
    lo mismo que la función original. Con ``meteo="todas_filas"``, ``ghi_mean``, ``temp_mean`` y ``rainfall``
    son la media de las lecturas de todas las filas del día (tengan o no potencia válida) y el filtro 2
    se evalúa sobre esa ``ghi_mean``. La energía se suma siempre sobre las filas con potencia válida.
    """
    if meteo not in METEO:
        raise ValueError(f"meteo desconocido: {meteo}")
    sorted_df = raw_df.sort_values("datetime").reset_index(drop=True)
    diffs = sorted_df["datetime"].diff().dt.total_seconds().dropna()
    positive_diffs = diffs[diffs > 0]
    median_interval_hours = float(positive_diffs.median() / 3600.0) if not positive_diffs.empty else (5.0 / 60.0)

    initial_rows = int(len(sorted_df))
    step1_mask = sorted_df["power_kw"].notna() & (sorted_df["power_kw"] >= 0)
    step1_df = sorted_df.loc[step1_mask].copy()
    step1_removed_rows = int(initial_rows - len(step1_df))

    daily = pipeline.aggregate_daily(step1_df, median_interval_hours=median_interval_hours, system_id=system_id)
    daily = daily[daily["year"].isin(pipeline.TARGET_YEARS)].copy()
    if meteo == "todas_filas":
        todas = medias_diarias_todas_filas(sorted_df)
        for col in ("ghi_mean", "temp_mean", "rainfall"):
            daily[col] = daily["date"].map(todas[col]).to_numpy()
    days_before_step2 = int(len(daily))
    step2_mask = ~((daily["ghi_mean"].fillna(0) <= 0) & (daily["energy_kwh"] > 0))
    step2_df = daily.loc[step2_mask].copy()
    step2_removed_days = int(days_before_step2 - len(step2_df))

    valid_days_per_year = step2_df.groupby("year").size()
    invalid_years = sorted(valid_days_per_year[valid_days_per_year < min_dias_anio].index.tolist())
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


def medias_diarias_todas_filas(filtrado: pd.DataFrame) -> pd.DataFrame:
    """Por día: media de las lecturas en rango de TODAS las filas (no solo las de potencia válida)
    para ghi, temperatura y lluvia, y máximo diario de la lluvia (``rainfall_max``)."""
    fecha = filtrado["datetime"].dt.floor("D")
    g = filtrado.groupby(fecha)
    return pd.DataFrame(
        {
            "ghi_mean": g["ghi_wm2"].mean(),
            "temp_mean": g["temp_c"].mean(),
            "rainfall": g["rainfall_mm"].mean(),
            "rainfall_max": g["rainfall_mm"].max(),
        }
    )


def construir_panel_especificacion(
    system_id: str, especificacion: str, min_dias_anio: int = 200
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Lee los datos de cinco minutos y devuelve (panel, auditoría) de ``enviada``, ``filtrada`` o ``revisada``."""
    if especificacion not in ESPECIFICACIONES_PRINCIPALES:
        raise ValueError(f"Especificación desconocida: {especificacion}")
    raw = pipeline.load_system_raw(pipeline.SYSTEMS[system_id])
    if especificacion == "enviada":
        return pipeline.apply_qc_pipeline(raw, system_id) if min_dias_anio == 200 else construir_panel(raw, system_id, min_dias_anio)
    filtrado, _ = filtrar_lecturas(raw)
    del raw
    meteo = "todas_filas" if especificacion == "revisada" else "potencia_valida"
    return construir_panel(filtrado, system_id, min_dias_anio, meteo)


def aplicar_variante(panel: pd.DataFrame, filtrado: pd.DataFrame, variante: str) -> pd.DataFrame:
    """Variante de covariables sobre los mismos días del panel revisado.

    ``revisada_lluvia_max``: ``rainfall`` = máximo diario del contador sobre todas las filas (lecturas en rango).
    """
    if variante != "revisada_lluvia_max":
        raise ValueError(f"Variante desconocida: {variante}")
    todas = medias_diarias_todas_filas(filtrado)
    salida = panel.copy()
    salida["rainfall"] = salida["date"].map(todas["rainfall_max"]).to_numpy()
    return salida


def indicadores_diarios(
    filtrado: pd.DataFrame, p995: float | None = None
) -> tuple[pd.DataFrame, float]:
    """Indicadores diarios de cobertura y producción sobre lecturas ya filtradas por rango.

    Devuelve (tabla por día, P99,5 de la potencia positiva de 2011-2021).
    """
    potencia = filtrado["power_kw"]
    anio = filtrado["datetime"].dt.year
    if p995 is None:
        positivas = potencia[(potencia > 0) & (anio >= VENTANA[0]) & (anio <= VENTANA[1])]
        p995 = float(positivas.quantile(0.995)) if len(positivas) else float("nan")
    umbral = 0.01 * p995
    ghi = filtrado["ghi_wm2"]
    valida = potencia.notna() & (potencia >= 0)
    g50 = ghi > 50
    g200 = ghi > 200
    prod = potencia > umbral  # ausente -> False
    fecha = filtrado["datetime"].dt.floor("D")
    aux = pd.DataFrame(
        {
            "n_ghi50": g50,
            "n_ghi50_potencia_valida": g50 & valida,
            "n_ghi200": g200,
            "n_ghi200_produccion": g200 & prod,
        }
    )
    t = aux.groupby(fecha).sum().astype("int64")
    t.insert(0, "n_filas", fecha.groupby(fecha).size())
    t["fraccion_filas"] = t["n_filas"] / 288.0
    t["cobertura_ghi50"] = np.where(t["n_ghi50"] > 0, t["n_ghi50_potencia_valida"] / t["n_ghi50"].where(t["n_ghi50"] > 0), np.nan)
    t["cobertura_completa"] = (t["fraccion_filas"] >= 0.9) & (t["cobertura_ghi50"] >= 0.9)
    t["fraccion_produccion"] = np.where(t["n_ghi200"] > 0, t["n_ghi200_produccion"] / t["n_ghi200"].where(t["n_ghi200"] > 0), np.nan)
    t["produccion_completa"] = t["fraccion_produccion"] >= 0.9
    t["umbral_produccion_kw"] = umbral
    t.index.name = "date"
    return t.reset_index(), p995


# ---------------------------------------------------------------- lectores de lo guardado

def _leer(ruta: Path, fechas: list[str]) -> pd.DataFrame:
    return pd.read_csv(ruta, parse_dates=fechas, float_precision="round_trip")


def leer_muestra_enviada(system_id: str, carpeta: Path | str = base.CARPETA_BASE) -> pd.DatetimeIndex:
    """Fechas de la muestra de estimación enviada (predicciones A_RF_RF de WP0)."""
    pred = base.leer_predicciones(system_id, "A_RF_RF", carpeta)
    return pd.DatetimeIndex(pred["date"])


def _carpeta_especificacion(especificacion: str, carpeta_wp1: Path | str) -> Path:
    if especificacion == "enviada":
        return base.CARPETA_BASE / "enviada"
    if especificacion in ("filtrada", "revisada"):
        return Path(carpeta_wp1) / especificacion
    raise ValueError(f"Especificación desconocida: {especificacion}")


def leer_panel(system_id: str, especificacion: str, carpeta_wp1: Path | str = CARPETA_WP1) -> pd.DataFrame:
    """Panel diario guardado de ``enviada`` (WP0), ``filtrada`` o ``revisada`` (WP1)."""
    return _leer(_carpeta_especificacion(especificacion, carpeta_wp1) / "panel_diario" / f"{system_id}.csv", ["date"])


def leer_predicciones(
    system_id: str, especificacion: str, config: str = "A_RF_RF", carpeta_wp1: Path | str = CARPETA_WP1
) -> pd.DataFrame:
    """diagnostics_df + fold guardados de ``enviada`` (WP0), ``filtrada`` o ``revisada`` (WP1)."""
    return _leer(_carpeta_especificacion(especificacion, carpeta_wp1) / "predicciones" / f"{system_id}__{config}.csv", ["date"])


def leer_panel_especificacion(system_id: str, nombre: str, carpeta: Path | str = CARPETA_WP1) -> pd.DataFrame:
    """Panel guardado de una variante (``revisada_lluvia_max``) o de un umbral sobre la revisada
    (``min150``, ``min200``, ``min250``, ``min300``)."""
    return _leer(Path(carpeta) / "especificaciones" / "paneles" / f"{system_id}__{nombre}.csv", ["date"])


def leer_resultados(carpeta: Path | str = CARPETA_WP1) -> pd.DataFrame:
    return pd.read_csv(Path(carpeta) / "especificaciones" / "resultados.csv", float_precision="round_trip")


def leer_indicadores(system_id: str, carpeta: Path | str = CARPETA_WP1) -> pd.DataFrame:
    return _leer(Path(carpeta) / "indicadores_diarios" / f"{system_id}.csv", ["date"])


def leer_inventario(carpeta: Path | str = CARPETA_WP1) -> pd.DataFrame:
    return _leer(Path(carpeta) / "inventario_fuera_de_rango.csv", ["date"])

