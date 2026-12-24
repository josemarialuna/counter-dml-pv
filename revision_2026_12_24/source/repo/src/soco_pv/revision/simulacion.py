"""WP4-A: generador de series simuladas con pérdida conocida.

Modelo: E_sim = E0 * rho* * L * g, con E0 = k * H * f (H: irradiación diaria en kWh/m2, f: factor de temperatura),
rho* = exp(e*) con residuos e* remuestreados por bloques estacionales de años reales (ver ``calibrar`` y ``simular``).
No ajusta bosques aleatorios ni modifica ``pipeline.py``.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from soco_pv.double_ml import pipeline
from soco_pv.revision import especificacion as esp

EMPLAZAMIENTOS: dict[str, dict] = {
    "alice": {"base": "DS3", "indice": 0, "sistemas": [f"DS{i}" for i in range(1, 15)]},
    "yulara": {"base": "DS17", "indice": 1, "sistemas": [f"DS{i}" for i in range(15, 22)]},
}

# Orden fijo: define el índice de escenario de la semilla.
ESCENARIOS = ("lineal_0", "lineal_05", "lineal_1", "lineal_2", "parada", "salto", "sensor", "huecos")
R_LINEAL = {"lineal_0": 0.0, "lineal_05": 0.005, "lineal_1": 0.01, "lineal_2": 0.02}
R_SUBYACENTE = {**R_LINEAL, "parada": 0.005, "huecos": 0.005, "salto": 0.0, "sensor": 0.0}

SEMILLA = 42
COEF_TEMPERATURA = 0.004
TRAMOS = ((1, 90), (91, 180), (181, 270), (271, 366))
MIN_DIAS_DONANTE = 60
H_MIN = 0.5
DIAS_PARADA = 270
FACTOR_PARADA = 0.3
FACTOR_SALTO = 0.85
SESGO_SENSOR = 0.01
COLS_SALIDA = ["date", "system", "year", "month", "energy_kwh", "ghi_mean", "temp_mean", "rainfall"]
COLS_AUX = ["E0", "L", "g", "e_sim", "ghi_real", "tau"]


@dataclass
class Calibracion:
    emplazamiento: str
    sistema: str
    serie: pd.DataFrame  # serie base completa con H, f, tau
    k: float
    a: float
    b: float
    residuos: pd.Series  # por fecha, solo días de calibración
    dias_calibracion: pd.DataFrame  # fecha, year, doy, tramo, H, f, E, tau, e
    donantes: dict[int, dict[int, int]]  # tramo -> {año: días de calibración}
    r2_niveles: float
    sd_e: float
    ac1_e: float


def _tramo_de(doy: int) -> int:
    for i, (lo, hi) in enumerate(TRAMOS, start=1):
        if lo <= doy <= hi:
            return i
    raise ValueError(f"Día del año fuera de rango: {doy}")


def _ac1(fechas: pd.Series, valores: np.ndarray) -> float:
    """Autocorrelación de orden 1 (Pearson) entre pares de días consecutivos."""
    s = pd.Series(np.asarray(valores, dtype=float), index=pd.DatetimeIndex(fechas))
    sig = s.shift(-1, freq="D")
    par = pd.concat([s, sig], axis=1, keys=["a", "b"]).dropna()
    return float(np.corrcoef(par["a"], par["b"])[0, 1])


def serie_base(emplazamiento: str) -> pd.DataFrame:
    """Serie real del sistema base (muestra de A_RF_RF revisada) con H, f, tau e indicadores."""
    base = EMPLAZAMIENTOS[emplazamiento]["base"]
    return _serie_base(base).copy()


@lru_cache(maxsize=None)
def _serie_base(base: str) -> pd.DataFrame:
    pred = esp.leer_predicciones(base, "revisada", "A_RF_RF")
    df = pred[["date", "system", "year", "energy_kwh", "ghi_mean", "temp_mean", "rainfall"]].copy()
    df["month"] = df["date"].dt.month
    ind = esp.leer_indicadores(base)[["date", "cobertura_completa", "produccion_completa"]]
    df = df.merge(ind, on="date", how="left")
    df["cobertura_completa"] = df["cobertura_completa"].fillna(False).astype(bool)
    df["produccion_completa"] = df["produccion_completa"].fillna(False).astype(bool)
    df = df.sort_values("date").reset_index(drop=True)
    df["H"] = np.maximum(df["ghi_mean"].to_numpy(dtype=float), 0.0) * 24.0 / 1000.0
    df["f"] = 1.0 - COEF_TEMPERATURA * (df["temp_mean"].to_numpy(dtype=float) - 25.0)
    df["tau"] = (df["date"] - df["date"].iloc[0]).dt.days.to_numpy(dtype=float) / 365.25
    return df


@lru_cache(maxsize=None)
def calibrar(emplazamiento: str) -> Calibracion:
    base = EMPLAZAMIENTOS[emplazamiento]["base"]
    serie = _serie_base(base)
    m = (
        serie["cobertura_completa"] & serie["produccion_completa"]
        & (serie["H"] > H_MIN) & (serie["energy_kwh"] > 0)
    )
    cal = serie.loc[m].copy()
    z = np.log(cal["energy_kwh"].to_numpy() / (cal["H"].to_numpy() * cal["f"].to_numpy()))
    tau = cal["tau"].to_numpy()
    b, a = np.polyfit(tau, z, 1)
    e = z - (a + b * tau)
    cal["e"] = e
    cal["doy"] = cal["date"].dt.dayofyear
    cal["tramo"] = cal["doy"].map(_tramo_de)
    cal["anio"] = cal["date"].dt.year

    ehat = np.exp(a + b * tau) * cal["H"].to_numpy() * cal["f"].to_numpy()
    y = cal["energy_kwh"].to_numpy()
    r2 = 1.0 - np.sum((y - ehat) ** 2) / np.sum((y - y.mean()) ** 2)

    donantes: dict[int, dict[int, int]] = {}
    for t in range(1, len(TRAMOS) + 1):
        cuenta = cal.loc[cal["tramo"] == t].groupby("anio").size()
        donantes[t] = {int(an): int(n) for an, n in cuenta.items() if n >= MIN_DIAS_DONANTE}

    return Calibracion(
        emplazamiento=emplazamiento, sistema=base, serie=serie, k=float(np.exp(a)), a=float(a), b=float(b),
        residuos=pd.Series(e, index=cal["date"].to_numpy()), dias_calibracion=cal[
            ["date", "anio", "doy", "tramo", "H", "f", "energy_kwh", "tau", "e"]
        ].reset_index(drop=True),
        donantes=donantes, r2_niveles=float(r2), sd_e=float(np.std(e, ddof=1)),
        ac1_e=_ac1(cal["date"], e),
    )


def _residuos_donantes(cal: Calibracion) -> dict[tuple[int, int], tuple[np.ndarray, np.ndarray]]:
    """(año, tramo) -> (doy ordenados, residuos) de los días de calibración."""
    out = {}
    d = cal.dias_calibracion
    for (an, t), g in d.groupby(["anio", "tramo"]):
        g = g.sort_values("doy")
        out[(int(an), int(t))] = (g["doy"].to_numpy(), g["e"].to_numpy())
    return out


def _ruido(cal: Calibracion, fechas: pd.Series, rng: np.random.Generator) -> np.ndarray:
    """Residuos e* para cada fecha: donante sorteado por (año simulado, tramo)."""
    res = _residuos_donantes(cal)
    anios = fechas.dt.year.to_numpy()
    doys = fechas.dt.dayofyear.to_numpy().copy()
    es_29f = (fechas.dt.month.to_numpy() == 2) & (fechas.dt.day.to_numpy() == 29)
    doy_busqueda = np.where(es_29f, 59, doys)
    tramos = np.array([_tramo_de(int(x)) for x in doys])
    e_sim = np.empty(len(fechas))
    sorteo: dict[tuple[int, int], int] = {}
    for an in sorted(set(anios.tolist())):
        for t in range(1, len(TRAMOS) + 1):
            donantes = sorted(cal.donantes[t])
            sorteo[(an, t)] = int(rng.choice(donantes))
    for i in range(len(fechas)):
        don = sorteo[(int(anios[i]), int(tramos[i]))]
        d_doy, d_e = res[(don, int(tramos[i]))]
        j = int(doy_busqueda[i])
        pos = np.flatnonzero(d_doy == j)
        if len(pos):
            e_sim[i] = d_e[pos[0]]
        else:
            e_sim[i] = d_e[int(np.argmin(np.abs(d_doy - j)))]  # el más cercano; empate: el de menor día del año
    return e_sim


@lru_cache(maxsize=None)
def mascara_huecos(emplazamiento: str) -> tuple[str, pd.DataFrame]:
    """Sistema máscara (menor media de cobertura_ghi50 sobre su panel revisado) y tabla de candidatos."""
    info = EMPLAZAMIENTOS[emplazamiento]
    filas = []
    for s in info["sistemas"]:
        if s == info["base"]:
            continue
        fechas = esp.leer_panel(s, "revisada")["date"]
        ind = esp.leer_indicadores(s)
        ind = ind[ind["date"].isin(fechas)]
        filas.append({
            "emplazamiento": emplazamiento, "sistema": s, "n_dias_panel": int(len(fechas)),
            "n_dias_con_cobertura": int(ind["cobertura_ghi50"].notna().sum()),
            "media_cobertura_ghi50": float(ind["cobertura_ghi50"].mean()),
        })
    tabla = pd.DataFrame(filas)
    elegido = str(tabla.loc[tabla["media_cobertura_ghi50"].idxmin(), "sistema"])
    tabla["elegido"] = tabla["sistema"] == elegido
    return elegido, tabla


def _componentes(emplazamiento: str, escenario: str) -> pd.DataFrame:
    """Serie base con tau, L y g del escenario (sin ruido), ya sin los días descartados."""
    if escenario not in ESCENARIOS:
        raise ValueError(f"Escenario desconocido: {escenario}")
    df = _serie_base(EMPLAZAMIENTOS[emplazamiento]["base"]).copy()
    tau = df["tau"].to_numpy()
    T = float(tau[-1])
    g = np.ones(len(df))
    if escenario in R_LINEAL:
        L = 1.0 - R_LINEAL[escenario] * tau
    elif escenario == "parada":
        inicio = df["date"].iloc[int(np.flatnonzero(tau >= 0.6 * T)[0])]
        m = np.where((df["date"] >= inicio) & (df["date"] < inicio + pd.Timedelta(days=DIAS_PARADA)), FACTOR_PARADA, 1.0)
        L = (1.0 - 0.005 * tau) * m
    elif escenario == "salto":
        L = np.where(tau >= 0.5 * T, FACTOR_SALTO, 1.0)
    elif escenario == "sensor":
        L = np.ones(len(df))
    else:  # huecos
        L = 1.0 - 0.005 * tau
        masc, _ = mascara_huecos(emplazamiento)
        panel = esp.leer_panel(masc, "revisada")[["date"]]
        ind = esp.leer_indicadores(masc)[["date", "cobertura_ghi50"]]
        cob = panel.merge(ind, on="date", how="left")
        df = df.merge(cob, on="date", how="left")
        conserva = df["cobertura_ghi50"].notna().to_numpy() & df["date"].isin(panel["date"]).to_numpy()
        g = np.clip(df["cobertura_ghi50"].to_numpy(dtype=float), 0.0, 1.0)
        df = df.loc[conserva].reset_index(drop=True)
        L, g = L[conserva], g[conserva]
    df["L"] = L
    df["g"] = g
    return df.reset_index(drop=True)


def simular(emplazamiento: str, escenario: str, rep: int, ruido: bool = True) -> pd.DataFrame:
    """Serie simulada lista para ``pipeline.estimar_dml``, más columnas auxiliares."""
    cal = calibrar(emplazamiento)
    comp = _componentes(emplazamiento, escenario)
    e0 = cal.k * comp["H"].to_numpy() * comp["f"].to_numpy()
    if ruido:
        rng = np.random.default_rng([SEMILLA, EMPLAZAMIENTOS[emplazamiento]["indice"], int(rep)])
        # El ruido se sortea sobre la serie base completa para que no dependa de los días descartados.
        e_completo = pd.Series(_ruido(cal, cal.serie["date"], rng), index=cal.serie["date"])
        e_sim = e_completo.reindex(comp["date"]).to_numpy()
    else:
        e_sim = np.zeros(len(comp))
    energia = e0 * np.exp(e_sim) * comp["L"].to_numpy() * comp["g"].to_numpy()
    ghi_real = comp["ghi_mean"].to_numpy(dtype=float)
    ghi = ghi_real * (1.0 + SESGO_SENSOR * comp["tau"].to_numpy()) if escenario == "sensor" else ghi_real.copy()
    out = pd.DataFrame({
        "date": comp["date"], "system": comp["system"], "year": comp["year"], "month": comp["month"],
        "energy_kwh": energia, "ghi_mean": ghi, "temp_mean": comp["temp_mean"], "rainfall": comp["rainfall"],
        "E0": e0, "L": comp["L"], "g": comp["g"], "e_sim": e_sim, "ghi_real": ghi_real, "tau": comp["tau"],
    })
    return out


def _pendiente_d(y: np.ndarray, year: np.ndarray) -> tuple[float, float, float]:
    """(pendiente de MCO de y sobre D_normalized, year_span, media de y)."""
    span = float(year.max() - year.min())
    d = (year - year.min()) / span
    pend = float(np.polyfit(d, y, 1)[0])
    return pend, span, float(np.mean(y))


def verdad(emplazamiento: str, escenario: str) -> dict[str, float]:
    comp = _componentes(emplazamiento, escenario)
    year = comp["year"].to_numpy(dtype=float)
    lg = comp["L"].to_numpy() * comp["g"].to_numpy()
    sub = 1.0 - R_SUBYACENTE[escenario] * comp["tau"].to_numpy()
    res = {}
    for nombre, y in (("verdad_total", lg), ("verdad_subyacente", sub)):
        pend, span, media = _pendiente_d(y, year)
        res[nombre] = float(-pend / span / media * 100.0) + 0.0
    return res


def tasa_estimador_a(serie: pd.DataFrame) -> float:
    """Tasa del estimador A (MCO de la energía sobre D_normalized) convertida con ``theta_to_plr``."""
    pend, span, media = _pendiente_d(serie["energy_kwh"].to_numpy(dtype=float), serie["year"].to_numpy(dtype=float))
    return float(pipeline.theta_to_plr(pend, media, span))


def inyectar(panel: pd.DataFrame, r: float) -> pd.DataFrame:
    """Copia del panel con energía multiplicada por (1 - r*tau), tau en años desde el primer día del panel."""
    out = panel.copy()
    fechas = pd.to_datetime(out["date"])
    tau = (fechas - fechas.min()).dt.days.to_numpy(dtype=float) / 365.25
    out["energy_kwh"] = out["energy_kwh"].to_numpy(dtype=float) * (1.0 - r * tau)
    return out

