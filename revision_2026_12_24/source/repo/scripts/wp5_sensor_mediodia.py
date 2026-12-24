"""WP5: estabilidad del sensor de irradiancia global a mediodía en días despejados (datos de cinco minutos).

Uso:
    .venv/Scripts/python.exe scripts/wp5_sensor_mediodia.py [--sistemas DS3 DS17]

Contraste independiente del satélite. En un día despejado, la irradiancia global a mediodía depende casi solo de
la geometría solar; un modelo de cielo claro sin tendencia temporal sirve de referencia fija y una deriva del
cociente lectura/modelo entre años indica un cambio del sensor (o de su calibración), no del cielo.

Selección de días despejados (no usa el nivel de la lectura salvo un suelo amplio, para no seleccionar sobre lo
que se mide): ventana 11:30-13:30 hora local, al menos 22 de las 24 lecturas válidas, coeficiente de variación del
cociente lectura/modelo de Haurwitz <= 1 %, salto máximo entre lecturas consecutivas <= 0,02 y cociente medio >= 0,8.

Salidas en ``revision_igpl/resultados/wp5_referencia_satelite/``:
- ``sensor_mediodia_diario__<DS>.csv``: una fila por día despejado.
- ``sensor_mediodia_anual.csv``: medianas anuales de cada cociente.
- ``sensor_mediodia_tendencias.csv``: pendiente en %/año sobre la media (negativa = disminuye), con un efecto fijo
  por mes del año, de las medianas mensuales (meses con al menos 5 días despejados).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.revision import covariables as cov  # noqa: E402

SALIDA = ROOT / "revision_igpl" / "resultados" / "wp5_referencia_satelite"
SITIOS = {
    "alice": {"lat": -23.762, "lon": 133.875, "alt": 577},
    "yulara": {"lat": -25.24, "lon": 130.98, "alt": 500},
}
HORA_INI, HORA_FIN = 11.5, 13.5
MIN_LECTURAS = 22
CV_MAX = 0.01
SALTO_MAX = 0.02
K_MIN = 0.8
MIN_DIAS_MES = 5
GAMMA = 0.004  # coeficiente de temperatura del modelo físico de WP4, aplicado aquí a la temperatura ambiente
VENTANA = (2011, 2021)


def pendiente_desestacionalizada(year, month, y) -> float:
    year, month, y = (np.asarray(v, dtype=float) for v in (year, month, y))
    tau = year + (month - 0.5) / 12
    meses = sorted(set(month.tolist()))
    X = np.column_stack([tau - tau.mean()] + [(month == m).astype(float) for m in meses])
    b = np.linalg.lstsq(X, y, rcond=None)[0][0]
    return float(100 * b / y.mean())


def dias_despejados(system_id: str) -> pd.DataFrame:
    sitio = "alice" if cov.es_alice(system_id) else "yulara"
    info = SITIOS[sitio]
    d = cov.leer_cinco_minutos(system_id)
    hora = d["datetime"].dt.hour + d["datetime"].dt.minute / 60.0
    d = d[(hora >= HORA_INI) & (hora < HORA_FIN) & d["datetime"].dt.year.between(*VENTANA)].copy()
    d = d.drop_duplicates(subset="datetime")
    tiempos = pd.DatetimeIndex(d["datetime"]).tz_localize("Australia/Darwin")
    loc = pvlib.location.Location(info["lat"], info["lon"], tz="Australia/Darwin", altitude=info["alt"])
    d["cs_haurwitz"] = loc.get_clearsky(tiempos, model="haurwitz")["ghi"].to_numpy()
    d["cs_ineichen"] = loc.get_clearsky(tiempos, model="ineichen")["ghi"].to_numpy()
    d["date"] = d["datetime"].dt.floor("D")
    d["k"] = d["ghi"] / d["cs_haurwitz"]
    d["salto"] = d.groupby("date")["k"].diff().abs()
    extras = [c for c in ("gti", "dhi", "pir") if c in d.columns]
    # Medias de la ventana solo con lecturas en las que la irradiancia global es válida.
    v = d[d["ghi"].notna()]
    g = v.groupby("date")
    dia = pd.DataFrame({
        "n": g["ghi"].size(), "ghi": g["ghi"].mean(), "cs_haurwitz": g["cs_haurwitz"].mean(),
        "cs_ineichen": g["cs_ineichen"].mean(), "k_cv": g["k"].std() / g["k"].mean(), "salto_max": g["salto"].max(),
        "temp": g["temp"].mean(), "power_kw": g["power_kw"].mean(), "n_power": g["power_kw"].count(),
    })
    for c in extras:
        ambos = v[v[c].notna()].groupby("date")
        dia[f"{c}_sobre_ghi"] = ambos[c].sum() / ambos["ghi"].sum()
    dia["k_haurwitz"] = dia["ghi"] / dia["cs_haurwitz"]
    dia["k_ineichen"] = dia["ghi"] / dia["cs_ineichen"]
    claro = dia[(dia["n"] >= MIN_LECTURAS) & (dia["k_cv"] <= CV_MAX) & (dia["salto_max"] <= SALTO_MAX)
                & (dia["k_haurwitz"] >= K_MIN)].copy()
    # Potencia normalizada por la irradiancia del modelo de cielo claro (no por el sensor), con y sin temperatura.
    con_p = claro["n_power"] >= MIN_LECTURAS
    claro["p_sobre_cs"] = np.where(con_p, claro["power_kw"] / (claro["cs_ineichen"] / 1000.0), np.nan)
    claro["p_sobre_cs_temp"] = claro["p_sobre_cs"] / (1.0 - GAMMA * (claro["temp"] - 25.0))
    claro["p_sobre_ghi"] = np.where(con_p, claro["power_kw"] / (claro["ghi"] / 1000.0), np.nan)
    claro["p_sobre_ghi_temp"] = claro["p_sobre_ghi"] / (1.0 - GAMMA * (claro["temp"] - 25.0))
    claro = claro.reset_index()
    claro.insert(0, "system", system_id)
    claro["year"], claro["month"] = claro["date"].dt.year, claro["date"].dt.month
    print(f"[{system_id}] dias con ventana completa: {int((dia['n'] >= MIN_LECTURAS).sum())}, despejados: {len(claro)}", flush=True)
    return claro


def satelite_en_dias(claro: pd.DataFrame, system_id: str) -> pd.DataFrame:
    """Añade el cociente irradiancia diaria de la estación / satélite (todo cielo) en los días despejados."""
    sitio = "alice" if cov.es_alice(system_id) else "yulara"
    ruta = SALIDA / f"power_diario_{sitio}.json"
    diario = SALIDA.parent / "wp5_covariables" / "covariables_diarias" / f"{system_id}.csv"
    if not ruta.exists() or not diario.exists():
        return claro
    p = json.load(open(ruta))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    s = pd.Series(p, dtype=float)
    s.index = pd.to_datetime(s.index, format="%Y%m%d")
    s[s < 0] = np.nan
    est = pd.read_csv(diario, usecols=["date", "ghi_mean"], parse_dates=["date"]).set_index("date")["ghi_mean"]
    claro = claro.copy()
    claro["estacion_sobre_satelite"] = (est.reindex(claro["date"]).to_numpy() * 24 / 1000) / s.reindex(claro["date"]).to_numpy()
    return claro


def resumir(claro: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    variables = [c for c in ("k_haurwitz", "k_ineichen", "gti_sobre_ghi", "dhi_sobre_ghi", "pir_sobre_ghi",
                             "estacion_sobre_satelite", "p_sobre_cs", "p_sobre_cs_temp", "p_sobre_ghi",
                             "p_sobre_ghi_temp") if c in claro.columns]
    sid = claro["system"].iloc[0]
    anual = claro.groupby("year")[variables].median()
    anual.insert(0, "dias_despejados", claro.groupby("year").size())
    anual = anual.reset_index()
    anual.insert(0, "system", sid)
    mensual = claro.groupby(["year", "month"])
    filas = []
    for var in variables:
        m = pd.DataFrame({"n": mensual[var].count(), "y": mensual[var].median()}).reset_index()
        m = m[(m["n"] >= MIN_DIAS_MES) & m["y"].notna()]
        if len(m) < 24:
            continue
        filas.append({"system": sid, "variable": var, "meses": len(m), "anio_ini": int(m["year"].min()),
                      "anio_fin": int(m["year"].max()),
                      "pendiente_pct_anio": pendiente_desestacionalizada(m["year"], m["month"], m["y"])})
    return anual, pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sistemas", nargs="+", default=["DS3", "DS17"])
    a = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    anuales, tendencias = [], []
    for sid in a.sistemas:
        claro = satelite_en_dias(dias_despejados(sid), sid)
        claro.to_csv(SALIDA / f"sensor_mediodia_diario__{sid}.csv", index=False)
        an, te = resumir(claro)
        anuales.append(an)
        tendencias.append(te)
    for nombre, partes in (("sensor_mediodia_anual.csv", anuales), ("sensor_mediodia_tendencias.csv", tendencias)):
        ruta = SALIDA / nombre
        nuevo = pd.concat(partes, ignore_index=True)
        if ruta.exists():
            previo = pd.read_csv(ruta)
            nuevo = pd.concat([previo[~previo["system"].isin(a.sistemas)], nuevo], ignore_index=True)
        nuevo.to_csv(ruta, index=False)
    pd.set_option("display.width", 250)
    print(pd.concat(anuales, ignore_index=True).round(4).to_string(index=False))
    print(pd.concat(tendencias, ignore_index=True).round(3).to_string(index=False))


if __name__ == "__main__":
    main()

