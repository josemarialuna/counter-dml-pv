"""Tasas DML (C) y regresión lineal (L) en las dos unidades: sobre la energía media y sobre el nivel inicial ajustado.

Copia la lógica de ``tasas`` de ``scripts/wp6_tabla_unidad_comun.py`` (que no se modifica), con las covariables como
parámetro para poder usar la irradiancia del satélite en lugar de la de la estación.

- theta C: ``sum(D_tilde * Y_tilde) / sum(D_tilde ** 2)``.
- theta L: coeficiente de ``D_normalized`` en la regresión de la energía sobre constante, ``D_normalized`` y covariables.
- Tasa sobre la media: ``pipeline.theta_to_plr(theta, Ē, años)``.
- Tasa inicial: ``-(theta / años) / E0 * 100`` con ``E0 = Ē - theta * D̄``.
Pérdida positiva, %/año. ``años`` = ``year.max() - year.min()`` de la tabla.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from soco_pv.double_ml import pipeline


def tasas(diag: pd.DataFrame, features: list[str] | None = None) -> dict:
    """Estimadores C y L sobre una tabla con energy_kwh, D_normalized, covariables, Y_tilde, D_tilde, year."""
    features = list(features or pipeline.FEATURES)
    Y = diag["energy_kwh"].to_numpy(dtype=float)
    D = diag["D_normalized"].to_numpy(dtype=float)
    Yt = diag["Y_tilde"].to_numpy(dtype=float)
    Dt = diag["D_tilde"].to_numpy(dtype=float)
    anos = float(diag["year"].max() - diag["year"].min())
    media, dmedia = float(Y.mean()), float(D.mean())
    X = np.column_stack([np.ones(len(Y)), D, diag[features].to_numpy(dtype=float)])
    th = {"C": float(np.dot(Dt, Yt) / np.dot(Dt, Dt)), "L": float(np.linalg.lstsq(X, Y, rcond=None)[0][1])}
    out = {"anos": anos, "dias": int(len(Y)), "energia_media": media, "d_media": dmedia}
    for k, t in th.items():
        e0 = media - t * dmedia
        out[f"theta_{k}"] = t
        out[f"E0_{k}"] = e0
        out[f"plr_{k}_media"] = float(pipeline.theta_to_plr(t, media, anos))
        out[f"plr_{k}_inicial"] = -(t / anos) / e0 * 100.0
    return out

