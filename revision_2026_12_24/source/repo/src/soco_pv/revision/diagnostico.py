"""WP5-A: diagnóstico de las alarmas a partir de los datos diarios ya guardados (especificación ``revisada``).

No modifica ``pipeline.py``. Contiene: series mensuales y anuales, ajuste de la forma de la tendencia
(M0-M4 por MCO), y las restricciones de panel (días completos, sin episodios documentados).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

# Episodios documentados (fechas incluidas).
EPISODIOS: dict[str, list[tuple[str, str]]] = {
    "DS8": [("2015-11-13", "2016-06-08"), ("2018-01-01", "2018-06-30")],
    "DS9": [("2013-05-01", "2017-10-31")],
    **{f"DS{i}": [("2020-01-01", "2020-12-31")] for i in range(15, 22)},
}
MIN_DIAS_MES = 10
MIN_MESES_LADO = 6
MIN_DIAS_ANIO = 200
MIN_ANIOS = 3
MODELOS = ("M0", "M1", "M2", "M3", "M4")
# Parámetros por modelo, k = 1, 2, 3, 4, 4 (la fecha de cambio cuenta como parámetro): ver ``ajustar_forma``.


# ------------------------------------------------------------------ series

def unir_predicciones_indicadores(pred: pd.DataFrame, ind: pd.DataFrame) -> pd.DataFrame:
    """Une por fecha (izquierda sobre las predicciones). Las columnas booleanas quedan como float (1/0/NaN)."""
    cols = ["date", "cobertura_ghi50", "cobertura_completa", "fraccion_produccion", "produccion_completa"]
    ind = ind[cols].copy()
    for c in ("cobertura_completa", "produccion_completa"):
        ind[c] = ind[c].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0}).astype(float)
    return pred.merge(ind, on="date", how="left")


def fraccion_sin_indicador(unido: pd.DataFrame) -> float:
    return float(unido["cobertura_completa"].isna().mean())


def _resumen(g: pd.DataFrame, umbral_sin_prod: float) -> pd.Series:
    return pd.Series(
        {
            "n_dias": len(g),
            "energia_media": g["energy_kwh"].mean(),
            "energia_mediana": g["energy_kwh"].median(),
            "y_hat_oof_media": g["y_hat_oof"].mean(),
            "Y_tilde_media": g["Y_tilde"].mean(),
            "Y_tilde_mediana": g["Y_tilde"].median(),
            "cociente_energia_prediccion": g["energy_kwh"].sum() / g["y_hat_oof"].sum(),
            "pct_cobertura_completa": 100.0 * g["cobertura_completa"].mean(),
            "pct_produccion_completa": 100.0 * g["produccion_completa"].mean(),
            "n_dias_sin_produccion": int((g["energy_kwh"] < umbral_sin_prod).sum()),
        }
    )


def series_periodo(unido: pd.DataFrame, system_id: str, periodo: str) -> pd.DataFrame:
    """Series por mes (``periodo='mes'``) o por año (``'anio'``) de un sistema."""
    umbral = 0.01 * float(np.percentile(unido["energy_kwh"], 99))
    u = unido.copy()
    if periodo == "mes":
        u["_p"] = u["date"].dt.to_period("M").dt.to_timestamp()
        nombre = "mes"
    else:
        u["_p"] = u["date"].dt.year
        nombre = "anio"
    filas = []
    for p, g in u.groupby("_p"):
        s = _resumen(g, umbral)
        s[nombre] = p
        filas.append(s)
    t = pd.DataFrame(filas)
    t.insert(0, "system", system_id)
    t = t[["system", nombre] + [c for c in t.columns if c not in ("system", nombre)]]
    t["n_dias"] = t["n_dias"].astype(int)
    t["n_dias_sin_produccion"] = t["n_dias_sin_produccion"].astype(int)
    if periodo != "mes":
        t["anio"] = t["anio"].astype(int)
    t["umbral_sin_produccion_kwh"] = umbral
    return t.reset_index(drop=True)


# ------------------------------------------------------------------ forma de la tendencia

def serie_r_mensual(pred: pd.DataFrame) -> pd.DataFrame:
    """Media mensual de r_t = 100·Y_tilde/energía media de la muestra, solo meses con >= 10 días.

    Devuelve columnas ``inicio_mes``, ``tau`` (años desde el centro del primer mes), ``r``.
    """
    e_media = float(pred["energy_kwh"].mean())
    u = pred.copy()
    u["r"] = 100.0 * u["Y_tilde"] / e_media
    u["inicio_mes"] = u["date"].dt.to_period("M").dt.to_timestamp()
    g = u.groupby("inicio_mes").agg(n=("r", "size"), r=("r", "mean")).reset_index()
    g = g[g["n"] >= MIN_DIAS_MES].reset_index(drop=True)
    centro = g["inicio_mes"] + pd.to_timedelta(g["inicio_mes"].dt.days_in_month / 2.0, unit="D")
    g["tau"] = (centro - centro.iloc[0]).dt.total_seconds() / (365.25 * 86400.0)
    g["centro"] = centro
    return g


def _mco(X: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    return beta, float(res @ res)


def _bic(scr: float, n: int, k: int) -> float:
    return n * np.log(scr / n) + k * np.log(n)


def ajustar_forma(g: pd.DataFrame) -> dict[str, Any]:
    """Ajusta M0-M4 sobre la serie mensual ``g`` (columnas ``inicio_mes``, ``tau``, ``r``)."""
    tau = g["tau"].to_numpy(dtype=float)
    y = g["r"].to_numpy(dtype=float)
    n = len(y)
    uno = np.ones(n)
    out: dict[str, Any] = {"n_meses": n}
    k = {"M0": 1, "M1": 2, "M2": 3, "M3": 4, "M4": 4}

    _, scr0 = _mco(uno[:, None], y)
    b1, scr1 = _mco(np.column_stack([uno, tau]), y)

    # Candidatos: inicios de mes con >= 6 meses de la serie a cada lado.
    inicios = g["inicio_mes"]
    centro0 = g["centro"].iloc[0]
    candidatos = pd.date_range(inicios.iloc[0], inicios.iloc[-1], freq="MS")
    mejor: dict[str, tuple] = {}
    for c in candidatos:
        n_antes = int((inicios < c).sum())
        n_despues = n - n_antes
        if n_antes < MIN_MESES_LADO or n_despues < MIN_MESES_LADO:
            continue
        tc = (c - centro0).total_seconds() / (365.25 * 86400.0)
        paso = (tau >= tc).astype(float)
        hinge = np.maximum(0.0, tau - tc)
        for nombre, X in (
            ("M2", np.column_stack([uno, paso])),
            ("M3", np.column_stack([uno, tau, hinge])),
            ("M4", np.column_stack([uno, tau, paso])),
        ):
            beta, scr = _mco(X, y)
            if nombre not in mejor or scr < mejor[nombre][0]:
                mejor[nombre] = (scr, beta, c)

    scr = {"M0": scr0, "M1": scr1}
    for m in ("M2", "M3", "M4"):
        scr[m] = mejor[m][0] if m in mejor else np.nan
    for m in MODELOS:
        out[f"bic_{m}"] = _bic(scr[m], n, k[m]) if np.isfinite(scr[m]) else np.nan
    for m in ("M2", "M3", "M4"):
        out[f"fecha_cambio_{m}"] = mejor[m][2] if m in mejor else pd.NaT
    out["delta_M2_pct"] = mejor["M2"][1][1] if "M2" in mejor else np.nan
    out["delta_M4_pct"] = mejor["M4"][1][2] if "M4" in mejor else np.nan
    out["pendiente_M1_pct_anio"] = -b1[1]
    out["pendiente_M4_pct_anio"] = -mejor["M4"][1][1] if "M4" in mejor else np.nan
    if "M3" in mejor:
        out["pendiente_M3_tramo1_pct_anio"] = -mejor["M3"][1][1]
        out["pendiente_M3_tramo2_pct_anio"] = -(mejor["M3"][1][1] + mejor["M3"][1][2])
    else:
        out["pendiente_M3_tramo1_pct_anio"] = out["pendiente_M3_tramo2_pct_anio"] = np.nan

    def menor(ms):
        v = [(out[f"bic_{m}"], m) for m in ms if np.isfinite(out[f"bic_{m}"])]
        return min(v)[1] if v else ""

    out["modelo_preferido"] = menor(("M1", "M2", "M3"))
    out["recta_preferida_al_salto"] = bool(out["bic_M1"] <= out["bic_M2"]) if np.isfinite(out["bic_M2"]) else np.nan
    out["modelo_menor_bic_con_M4"] = menor(("M1", "M2", "M3", "M4"))
    return out


# ------------------------------------------------------------------ restricciones de panel

def restringir_dias_completos(panel: pd.DataFrame, ind: pd.DataFrame, con_produccion: bool) -> pd.DataFrame:
    """Días con ``cobertura_completa`` (y ``produccion_completa`` si se pide); los días sin indicador se excluyen."""
    u = unir_predicciones_indicadores(panel.assign(Y_tilde=0.0, y_hat_oof=0.0), ind)
    ok = u["cobertura_completa"] == 1.0
    if con_produccion:
        ok &= u["produccion_completa"] == 1.0
    return panel.loc[ok.to_numpy()].reset_index(drop=True)


def quitar_anios_cortos(panel: pd.DataFrame, minimo: int = MIN_DIAS_ANIO) -> pd.DataFrame:
    n = panel.groupby("year").size()
    return panel[panel["year"].isin(n[n >= minimo].index)].reset_index(drop=True)


def quitar_episodios(panel: pd.DataFrame, system_id: str) -> pd.DataFrame:
    p = panel
    for ini, fin in EPISODIOS.get(system_id, []):
        p = p[~((p["date"] >= pd.Timestamp(ini)) & (p["date"] <= pd.Timestamp(fin)))]
    return p.reset_index(drop=True)


def texto_dias_por_anio(panel: pd.DataFrame) -> str:
    n = panel.groupby("year").size()
    return "|".join(f"{int(a)}:{int(v)}" for a, v in n.items())

