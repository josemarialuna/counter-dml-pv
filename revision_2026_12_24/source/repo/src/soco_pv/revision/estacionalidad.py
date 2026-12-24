"""Términos de época del año para la sensibilidad al sesgo por estacionalidad (plan, «Parámetros fijados de antemano»,
21 de diciembre de 2026).

Variantes:
- ``base``: las covariables del estimador, sin cambios.
- ``estacional``: covariables + primer armónico anual (``est_sin``, ``est_cos``).
- ``interaccion``: lo anterior + irradiancia × armónico. Solo se usa con la regresión lineal.

El armónico es ``sin`` y ``cos`` de ``2·pi·día_del_año / 365,25``. No modifica ``pipeline.py``.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PERIODO = 365.25
COLS_ARMONICO = ["est_sin", "est_cos"]
VARIANTES = ("base", "estacional", "interaccion")


def anadir_armonicos(df: pd.DataFrame, irradiancias: tuple[str, ...] = ("ghi_mean",)) -> pd.DataFrame:
    """Copia de ``df`` con ``est_sin``, ``est_cos`` y, por cada irradiancia presente, ``<irr>_x_sin`` y ``<irr>_x_cos``."""
    out = df.copy()
    doy = pd.to_datetime(out["date"]).dt.dayofyear.to_numpy(dtype=float)
    angulo = 2.0 * np.pi * doy / PERIODO
    out["est_sin"] = np.sin(angulo)
    out["est_cos"] = np.cos(angulo)
    for irr in irradiancias:
        if irr in out.columns:
            valores = out[irr].to_numpy(dtype=float)
            out[f"{irr}_x_sin"] = valores * out["est_sin"].to_numpy()
            out[f"{irr}_x_cos"] = valores * out["est_cos"].to_numpy()
    return out


def covariables(base: list[str], variante: str, irradiancia: str = "ghi_mean") -> list[str]:
    """Lista de covariables de la variante. ``irradiancia`` es la columna de irradiancia incluida en ``base``."""
    base = list(base)
    if variante == "base":
        return base
    if variante == "estacional":
        return base + COLS_ARMONICO
    if variante == "interaccion":
        if irradiancia not in base:
            raise ValueError(f"La irradiancia {irradiancia} no está entre las covariables {base}")
        return base + COLS_ARMONICO + [f"{irradiancia}_x_sin", f"{irradiancia}_x_cos"]
    raise ValueError(f"Variante desconocida: {variante}")


def tasa_regresion(df: pd.DataFrame, features: list[str]) -> dict:
    """Regresión lineal de la energía sobre constante, año normalizado y ``features``, en las dos unidades de tasa.

    Misma muestra y mismo año normalizado que ``pipeline.estimar_dml``: se quitan las filas con ausentes en
    ``features``, ``energy_kwh`` o ``year`` y ``D = (year - min) / (max - min)``. Devuelve las mismas claves que
    ``unidad_comun.tasas`` para el estimador L.
    """
    features = list(features)
    datos = df.dropna(subset=features + ["energy_kwh", "year"])
    y = datos["energy_kwh"].to_numpy(dtype=float)
    anio = datos["year"].to_numpy(dtype=float)
    anos = float(anio.max() - anio.min())
    if anos <= 0:
        raise ValueError("El año no tiene variación.")
    d = (anio - anio.min()) / anos
    x = np.column_stack([np.ones(len(y)), d, datos[features].to_numpy(dtype=float)])
    theta = float(np.linalg.lstsq(x, y, rcond=None)[0][1])
    media, dmedia = float(y.mean()), float(d.mean())
    e0 = media - theta * dmedia
    return {
        "anos": anos, "dias": int(len(y)), "energia_media": media, "d_media": dmedia,
        "theta_L": theta, "E0_L": e0,
        "plr_L_media": -(theta / anos) / media * 100.0,
        "plr_L_inicial": -(theta / anos) / e0 * 100.0,
    }

