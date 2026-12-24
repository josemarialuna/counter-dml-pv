"""WP2: estimador DML generalizado (modelos, esquemas de pliegues y escala de tiempo) y estimadores simples.

No modifica ``soco_pv.double_ml.pipeline``: reutiliza ``build_rf``, ``build_ridge``, ``theta_to_plr`` y ``FEATURES``.
Con los valores por defecto ``estimar_dml_general`` reproduce ``pipeline.estimar_dml`` (learner rf/rf, 5 bloques, escala año).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.base import clone
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold

from soco_pv.double_ml import pipeline

ESQUEMAS_PLIEGUES = ("bloques5", "anio", "anio_franja30")
FRANJA_DIAS = 30
ESTACIONES = {12: "DEF", 1: "DEF", 2: "DEF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA", 8: "JJA", 9: "SON", 10: "SON", 11: "SON"}


def construir_modelo(tipo: str, semilla: int = 42):
    """Construye el modelo de las funciones auxiliares: ``rf``, ``ridge`` o ``gb``."""
    if tipo == "rf":
        modelo = pipeline.build_rf(200)
        modelo.set_params(random_state=semilla)
        return modelo
    if tipo == "ridge":
        return pipeline.build_ridge()
    if tipo == "gb":
        return GradientBoostingRegressor(random_state=semilla)
    raise ValueError(f"Modelo no soportado: {tipo}")


def generar_pliegues(fechas: pd.Series, esquema: str) -> list[dict[str, Any]]:
    """Lista de pliegues ``{'etiqueta', 'train', 'test'}`` (índices posicionales) para el esquema indicado.

    ``bloques5``: KFold(5) sin barajar. ``anio``: un pliegue por año natural. ``anio_franja30``: igual, quitando del
    entrenamiento los días con fecha en [1 ene - 30 d, 1 ene) o en (31 dic, 31 dic + 30 d] del año reservado.
    """
    fechas = pd.Series(pd.to_datetime(fechas)).reset_index(drop=True)
    n = len(fechas)
    if esquema == "bloques5":
        return [
            {"etiqueta": f"bloque{i}", "train": tr, "test": te}
            for i, (tr, te) in enumerate(KFold(n_splits=5, shuffle=False).split(np.arange(n)), start=1)
        ]
    if esquema not in ("anio", "anio_franja30"):
        raise ValueError(f"Esquema de pliegues desconocido: {esquema}")
    anios = fechas.dt.year.to_numpy()
    pliegues = []
    for a in sorted(set(anios.tolist())):
        test = np.where(anios == a)[0]
        train_mask = anios != a
        if esquema == "anio_franja30":
            ini = pd.Timestamp(year=a, month=1, day=1)
            fin = pd.Timestamp(year=a, month=12, day=31)
            antes = (fechas >= ini - pd.Timedelta(days=FRANJA_DIAS)) & (fechas < ini)
            despues = (fechas > fin) & (fechas <= fin + pd.Timedelta(days=FRANJA_DIAS))
            train_mask = train_mask & ~(antes | despues).to_numpy()
        pliegues.append({"etiqueta": str(a), "train": np.where(train_mask)[0], "test": test})
    return pliegues


def comprobar_pliegues(fechas: pd.Series, esquema: str, pliegues: list[dict[str, Any]]) -> None:
    """Lanza AssertionError si los pliegues no cumplen las propiedades del esquema."""
    fechas = pd.Series(pd.to_datetime(fechas)).reset_index(drop=True)
    todos = np.concatenate([p["test"] for p in pliegues])
    assert len(todos) == len(fechas) and len(set(todos.tolist())) == len(fechas), "los pliegues de prueba no son una partición"
    for p in pliegues:
        assert len(np.intersect1d(p["train"], p["test"])) == 0, "entrenamiento y prueba se solapan"
        if esquema in ("anio", "anio_franja30"):
            anios_test = fechas.iloc[p["test"]].dt.year.unique()
            assert len(anios_test) == 1, "el pliegue de prueba no es un único año natural"
            a = int(anios_test[0])
            assert int((fechas.dt.year == a).sum()) == len(p["test"]), "el pliegue no contiene todo el año"
            assert not (fechas.iloc[p["train"]].dt.year == a).any(), "el entrenamiento contiene el año reservado"
        if esquema == "anio_franja30":
            ini = pd.Timestamp(year=a, month=1, day=1)
            fin = pd.Timestamp(year=a, month=12, day=31)
            ftr = fechas.iloc[p["train"]]
            en_franja = ((ftr >= ini - pd.Timedelta(days=FRANJA_DIAS)) & (ftr < ini)) | (
                (ftr > fin) & (ftr <= fin + pd.Timedelta(days=FRANJA_DIAS))
            )
            assert not en_franja.any(), "el entrenamiento contiene días de la franja"


def estimar_dml_general(
    panel: pd.DataFrame,
    features: list[str] = pipeline.FEATURES,
    modelo_y: str = "rf",
    modelo_d: str = "rf",
    pliegues: str = "bloques5",
    escala: str = "anio",
    semilla: int = 42,
) -> dict[str, Any]:
    """DML-PLR con modelos, pliegues y escala de tiempo elegibles. Mismas claves que ``pipeline.estimar_dml``
    (``fold_diagnostics`` y ``pliegues`` son la misma tabla; ``diagnostics_df`` lleva además ``fold``)."""
    features = list(features)
    modelo_df = panel.dropna(subset=features + ["energy_kwh", "year"]).copy()
    if len(modelo_df) < 50:
        raise ValueError("No hay suficientes observaciones para estimar DML.")

    y = modelo_df["energy_kwh"].to_numpy(dtype=float)
    d_anio = modelo_df["year"].to_numpy(dtype=float)
    x = modelo_df[features].to_numpy(dtype=float)
    year_min, year_max = float(d_anio.min()), float(d_anio.max())
    if escala == "anio":
        span = year_max - year_min
        if span <= 0:
            raise ValueError("El tratamiento año no tiene variación.")
        d = (d_anio - year_min) / span
    elif escala == "fecha":
        fechas = pd.to_datetime(modelo_df["date"])
        f_min, f_max = fechas.min(), fechas.max()
        if f_max <= f_min:
            raise ValueError("El tratamiento fecha no tiene variación.")
        d = ((fechas - f_min) / (f_max - f_min)).to_numpy(dtype=float)
        span = (f_max - f_min).days / 365.25
    else:
        raise ValueError(f"Escala desconocida: {escala}")

    lista = generar_pliegues(modelo_df["date"], pliegues)
    comprobar_pliegues(modelo_df["date"], pliegues, lista)

    y_hat = np.zeros_like(y)
    d_hat = np.zeros_like(d)
    y_tilde = np.zeros_like(y)
    d_tilde = np.zeros_like(d)
    fold = np.zeros(len(y), dtype=int)
    filas = []
    varianzas = []
    base_y = construir_modelo(modelo_y, semilla)
    base_d = construir_modelo(modelo_d, semilla)
    for i, p in enumerate(lista, start=1):
        tr, te = p["train"], p["test"]
        my, md = clone(base_y), clone(base_d)
        my.fit(x[tr], y[tr])
        md.fit(x[tr], d[tr])
        yp, dp = my.predict(x[te]), md.predict(x[te])
        y_hat[te], d_hat[te] = yp, dp
        y_tilde[te] = y[te] - yp
        d_tilde[te] = d[te] - dp
        fold[te] = i
        v = float(np.var(d_tilde[te], ddof=1)) if len(te) > 1 else 0.0
        varianzas.append(v)
        filas.append({"fold": i, "etiqueta": p["etiqueta"], "n_train": int(len(tr)), "n_test": int(len(te)), "var_d_tilde": v})

    denom = float(np.dot(d_tilde, d_tilde))
    if denom <= 1e-12:
        raise ValueError("La varianza residual del tratamiento es casi nula; overlap insuficiente.")
    theta = float(np.dot(d_tilde, y_tilde) / denom)
    eps = y_tilde - theta * d_tilde
    se_sq = float(np.sum((d_tilde * eps) ** 2) / (denom ** 2))
    se = float(math.sqrt(se_sq)) if se_sq >= 0 else np.nan
    t_stat = float(theta / se) if se and se > 0 else np.nan
    p_value = float(2 * (1 - norm.cdf(abs(t_stat)))) if pd.notna(t_stat) else np.nan
    mean_energy = float(np.mean(y))
    plr = float(pipeline.theta_to_plr(theta, mean_energy=mean_energy, year_span=span))
    ci = sorted(
        [
            pipeline.theta_to_plr(theta - 1.96 * se, mean_energy=mean_energy, year_span=span),
            pipeline.theta_to_plr(theta + 1.96 * se, mean_energy=mean_energy, year_span=span),
        ]
    )

    diag = modelo_df[["date", "system", "year", "energy_kwh"] + features].copy()
    diag["D_normalized"] = d
    diag["Y_tilde"] = y_tilde
    diag["D_tilde"] = d_tilde
    diag["epsilon_hat"] = eps
    diag["y_hat_oof"] = y_hat
    diag["d_hat_oof"] = d_hat
    diag["fold"] = fold
    tabla_pliegues = pd.DataFrame(filas)
    return {
        "theta": theta,
        "se": se,
        "t_stat": t_stat,
        "p_value": p_value,
        "plr_pct": plr,
        "ci_95_plr_low": float(ci[0]),
        "ci_95_plr_high": float(ci[1]),
        "var_d_tilde": float(np.var(d_tilde, ddof=1)),
        "var_d_tilde_by_fold": varianzas,
        "r2_nuisance_y": float(r2_score(y, y_hat)),
        "r2_nuisance_d": float(r2_score(d, d_hat)),
        "year_min": year_min,
        "year_max": year_max,
        "year_span": float(span),
        "mean_energy": mean_energy,
        "n_obs": int(len(modelo_df)),
        "fold_diagnostics": tabla_pliegues,
        "pliegues": tabla_pliegues,
        "diagnostics_df": diag,
    }


def estimadores_simples(pred: pd.DataFrame) -> dict[str, float]:
    """Estimadores A, L, B, C y C con constante, como tasa (%/año), a partir de una tabla de predicciones guardada."""
    feats = pipeline.FEATURES
    Y = pred["energy_kwh"].to_numpy(dtype=float)
    D = pred["D_normalized"].to_numpy(dtype=float)
    Yt = pred["Y_tilde"].to_numpy(dtype=float)
    Dt = pred["D_tilde"].to_numpy(dtype=float)
    span = float(pred["year"].max() - pred["year"].min())
    media = float(Y.mean())

    Dc = D - D.mean()
    theta_a = float(np.dot(Dc, Y - Y.mean()) / np.dot(Dc, Dc))
    X = np.column_stack([np.ones(len(Y)), D, pred[feats].to_numpy(dtype=float)])
    theta_l = float(np.linalg.lstsq(X, Y, rcond=None)[0][1])
    theta_b = float(np.dot(Dc, Yt) / np.dot(Dc, Dc))
    theta_c = float(np.dot(Dt, Yt) / np.dot(Dt, Dt))
    Dtc = Dt - Dt.mean()
    theta_cc = float(np.dot(Dtc, Yt - Yt.mean()) / np.dot(Dtc, Dtc))

    def tasa(t: float) -> float:
        return float(pipeline.theta_to_plr(t, media, span))

    return {
        "n_obs": int(len(Y)),
        "plr_A": tasa(theta_a),
        "plr_L": tasa(theta_l),
        "plr_B": tasa(theta_b),
        "plr_C": tasa(theta_c),
        "plr_C_con_constante": tasa(theta_cc),
        "theta_B_sobre_theta_C": theta_b / theta_c,
        "var_D": float(np.var(D, ddof=1)),
        "var_D_tilde": float(np.var(Dt, ddof=1)),
    }

