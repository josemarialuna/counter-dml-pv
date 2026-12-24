"""WP4-B: estimadores e intervalos aplicados a las series simuladas (y a la inyección sobre paneles reales).

No modifica ``soco_pv.double_ml.pipeline``. El ajuste cruzado repite el de ``pipeline.estimar_dml`` (misma muestra,
D = año normalizado, ``KFold(5, shuffle=False)``, ``clone(make_learner(tipo, n_estimators=200))``), pero separa los
modelos de energía y de tiempo para poder reutilizar la predicción fuera de muestra del modelo del tiempo, que solo
depende de las covariables, de D y de los pliegues.
"""
from __future__ import annotations

import hashlib
import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import r2_score
from sklearn.model_selection import KFold

from soco_pv.double_ml import pipeline
from soco_pv.revision import estimadores as est
from soco_pv.revision import incertidumbre as inc

N_PLIEGUES = 5
N_ARBOLES = 200
CONFIGURACIONES = ("rf", "ridge")
INTERVALOS = ("nominal", "hac365", "hac90", "hac_auto", "bootstrap")
RETARDO_LARGO = 365
RETARDO_CORTO = 90
ESTIMADORES = ("A", "L", "B_rf", "C_rf", "B_ridge", "C_ridge")

# Caché de la predicción fuera de muestra del modelo del tiempo: clave = (tipo, huella de las covariables y de D).
_CACHE_TIEMPO: dict[tuple[str, str], np.ndarray] = {}


def preparar(serie: pd.DataFrame, features: list[str] | None = None) -> dict[str, Any]:
    """Muestra y variables como en ``estimar_dml``: quita filas con valores ausentes y normaliza el año."""
    features = list(features or pipeline.FEATURES)
    modelo = serie.dropna(subset=features + ["energy_kwh", "year"]).copy()
    if len(modelo) < max(50, N_PLIEGUES * 10):
        raise ValueError("No hay suficientes observaciones para estimar DML.")
    y = modelo["energy_kwh"].to_numpy(dtype=float)
    anio = modelo["year"].to_numpy(dtype=float)
    x = modelo[features].to_numpy(dtype=float)
    anio_min, anio_max = float(anio.min()), float(anio.max())
    span = anio_max - anio_min
    if span <= 0:
        raise ValueError("El tratamiento ano no tiene variacion.")
    d = (anio - anio_min) / span
    return {"modelo": modelo, "x": x, "y": y, "d": d, "year_span": span, "mean_energy": float(np.mean(y)),
            "features": features}


def _huella(tipo: str, x: np.ndarray, d: np.ndarray) -> tuple[str, str]:
    h = hashlib.blake2b(digest_size=16)
    h.update(np.ascontiguousarray(x).tobytes())
    h.update(np.ascontiguousarray(d).tobytes())
    return tipo, h.hexdigest()


def prediccion_oof(x: np.ndarray, objetivo: np.ndarray, tipo: str) -> np.ndarray:
    """Predicción fuera de muestra con KFold(5) sin barajar y el modelo ``tipo`` de ``pipeline.make_learner``."""
    oof = np.zeros_like(objetivo, dtype=float)
    for entrena, prueba in KFold(n_splits=N_PLIEGUES, shuffle=False).split(x):
        modelo = clone(pipeline.make_learner(tipo, n_estimators=N_ARBOLES))
        modelo.fit(x[entrena], objetivo[entrena])
        oof[prueba] = modelo.predict(x[prueba])
    return oof


def prediccion_tiempo(x: np.ndarray, d: np.ndarray, tipo: str, usar_cache: bool = True) -> np.ndarray:
    """Predicción OOF del modelo del tiempo; con ``usar_cache`` se reutiliza si covariables y D son idénticas."""
    if not usar_cache:
        return prediccion_oof(x, d, tipo)
    clave = _huella(tipo, x, d)
    if clave not in _CACHE_TIEMPO:
        _CACHE_TIEMPO[clave] = prediccion_oof(x, d, tipo)
    return _CACHE_TIEMPO[clave]


def ajuste_cruzado(serie: pd.DataFrame, tipo: str, usar_cache: bool = True, tipo_energia: str | None = None) -> dict[str, Any]:
    """Ajuste cruzado con el mismo modelo para energía y tiempo. Devuelve residuos, tabla de predicciones y R2."""
    p = preparar(serie)
    y_hat = prediccion_oof(p["x"], p["y"], tipo_energia or tipo)
    d_hat = prediccion_tiempo(p["x"], p["d"], tipo, usar_cache=usar_cache)
    y_tilde = p["y"] - y_hat
    d_tilde = p["d"] - d_hat
    modelo = p["modelo"]
    pred = modelo[["date", "system", "year", "energy_kwh"] + p["features"]].copy()
    pred["D_normalized"] = p["d"]
    pred["Y_tilde"] = y_tilde
    pred["D_tilde"] = d_tilde
    denom = float(np.dot(d_tilde, d_tilde))
    if denom <= 1e-12:
        raise ValueError("La varianza residual del tratamiento es casi nula; overlap insuficiente.")
    theta = float(np.dot(d_tilde, y_tilde) / denom)
    return {
        "pred": pred.reset_index(drop=True), "theta": theta, "year_span": p["year_span"],
        "mean_energy": p["mean_energy"], "r2_energia": float(r2_score(p["y"], y_hat)),
        "n_obs": int(len(modelo)),
    }


def intervalos_tasa_c(aj: dict[str, Any]) -> dict[str, tuple[float, float]]:
    """Intervalos de la tasa C (nominal, HAC 365/90/automático, remuestreo por bloques)."""
    pred = aj["pred"]
    dt = pred["D_tilde"].to_numpy(dtype=float)
    yt = pred["Y_tilde"].to_numpy(dtype=float)
    theta, media, span = aj["theta"], aj["mean_energy"], aj["year_span"]
    eps = yt - theta * dt
    suma_d2 = float(np.sum(dt ** 2))
    psi = inc.psi_calendario(pred["date"], dt, eps)
    n_cal = len(psi)
    out = {"nominal": inc.intervalo_plr(theta, inc.se_nominal(dt, eps), media, span)}
    for nombre, retardos in (("hac365", RETARDO_LARGO), ("hac90", RETARDO_CORTO),
                             ("hac_auto", inc.retardo_automatico(n_cal))):
        out[nombre] = inc.intervalo_plr(theta, inc.se_hac(psi, suma_d2, retardos), media, span)
    bs = inc.remuestreo_bloques(pred["date"], yt, dt, media, span)
    out["bootstrap"] = (bs["inf"], bs["sup"])
    return out


def tasas_sin_anio(serie: pd.DataFrame, tipo: str = "ridge") -> list[float]:
    """Tasa C con ajuste cruzado completo tras quitar cada año natural (D y span recalculados)."""
    tasas = []
    for a in sorted(serie["year"].unique().tolist()):
        aj = ajuste_cruzado(serie[serie["year"] != a], tipo, usar_cache=False)
        tasas.append(float(pipeline.theta_to_plr(aj["theta"], aj["mean_energy"], aj["year_span"])))
    return tasas


def fila_repeticion(serie: pd.DataFrame, con_intervalos: bool = True) -> dict[str, Any]:
    """Estimadores (y, si se pide, intervalos) de una serie para las dos configuraciones."""
    fila: dict[str, Any] = {}
    r2 = {}
    for cfg in CONFIGURACIONES:
        aj = ajuste_cruzado(serie, cfg)
        simples = est.estimadores_simples(aj["pred"])
        fila["n_obs"] = simples["n_obs"]
        fila["plr_A"], fila["plr_L"] = simples["plr_A"], simples["plr_L"]
        fila[f"plr_B_{cfg}"] = simples["plr_B"]
        fila[f"plr_C_{cfg}"] = simples["plr_C"]
        r2[cfg] = aj["r2_energia"]
        if con_intervalos:
            for nombre, (lo, hi) in intervalos_tasa_c(aj).items():
                fila[f"ic_{nombre}_{cfg}_inf"], fila[f"ic_{nombre}_{cfg}_sup"] = lo, hi
            if cfg == "ridge":
                jk = inc.jackknife_anios(fila["plr_C_ridge"], np.array(tasas_sin_anio(serie, "ridge")))
                fila["ic_jackknife_ridge_inf"], fila["ic_jackknife_ridge_sup"] = jk["inf"], jk["sup"]
    fila["r2_energia_rf"], fila["r2_energia_ridge"] = r2["rf"], r2["ridge"]
    return fila


def tasas_estimadores(panel: pd.DataFrame) -> dict[str, float]:
    """Las seis tasas (A, L, B y C con rf y ridge) de un panel, sin intervalos."""
    f = fila_repeticion(panel, con_intervalos=False)
    return {e: f[f"plr_{e}"] for e in ESTIMADORES}


def cambio_esperado(panel: pd.DataFrame, p: float, r: float) -> float:
    """Cambio de tasa p' - p esperado al multiplicar por (1 - r*tau) una energía con pérdida lineal de tasa p.

    Con E = E0*(1 - rho*tau) y rho = p/(100 + p*tau_medio), la energía inyectada es
    E0*(1 - (rho + r)*tau + rho*r*tau^2). Su pendiente por mínimos cuadrados sobre tau es
    -E0*((rho + r) - rho*r*c), con c = cov(tau^2, tau)/var(tau), y su media E0*(1 - (rho + r)*tau_medio + rho*r*media(tau^2)).
    """
    modelo = panel.dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"])
    fechas = pd.to_datetime(panel["date"])
    tau_todo = (fechas - fechas.min()).dt.days.to_numpy(dtype=float) / 365.25
    tau = pd.Series(tau_todo, index=panel.index).loc[modelo.index].to_numpy(dtype=float)
    tau_m = float(tau.mean())
    m2 = float(np.mean(tau ** 2))
    c = float(np.cov(tau ** 2, tau, ddof=0)[0, 1] / np.var(tau))
    rho = p / (100.0 + p * tau_m)
    p2 = 100.0 * ((rho + r) - rho * r * c) / (1.0 - (rho + r) * tau_m + rho * r * m2)
    return float(p2 - p)


def verificar_reproduccion(serie: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Compara theta del ajuste propio con ``pipeline.estimar_dml`` (diferencia relativa) para rf y ridge."""
    out = {}
    for cfg in CONFIGURACIONES:
        ref = pipeline.estimar_dml(serie, pipeline.FEATURES, learner_y=cfg, learner_d=cfg)
        aj = ajuste_cruzado(serie, cfg, usar_cache=False)
        out[cfg] = {
            "theta_referencia": ref["theta"], "theta_propio": aj["theta"],
            "dif_relativa": abs(aj["theta"] - ref["theta"]) / abs(ref["theta"]),
            "dif_r2_y": abs(aj["r2_energia"] - ref["r2_nuisance_y"]),
        }
    return out

