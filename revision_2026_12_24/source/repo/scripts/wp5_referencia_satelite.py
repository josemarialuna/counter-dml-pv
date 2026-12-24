"""WP5: contraste de la irradiancia de la estación con una referencia independiente por satélite.

Uso:
    .venv/Scripts/python.exe scripts/wp5_referencia_satelite.py [--sistemas DS1 ...] [--sin-ajustes]

Lee los JSON de NASA POWER guardados en la carpeta de salida (ver LEEME.md para las URL de descarga) y escribe:
- cociente_anual.csv: irradiancia de la estación y del satélite por año y su cociente (meses con al menos 25 días).
- tendencias.csv: tendencia desestacionalizada de la estación, del satélite, de su cociente y del índice de cielo claro.
- indice_cielo_claro_anual.csv: percentiles anuales de ghi_mean / irradiancia de cielo claro (Haurwitz, pvlib).
- tasas_irradiancia_satelite.csv: tasa DML de la especificación revisada con la irradiancia por satélite en lugar de la de la estación.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import especificacion as esp  # noqa: E402

SALIDA = pipeline.PROJECT_ROOT / "revision_igpl" / "resultados" / "wp5_referencia_satelite"
EMPLAZAMIENTOS = {
    "alice": {"base": "DS3", "lat": -23.762, "lon": 133.875, "alt": 577, "sistemas": [f"DS{i}" for i in range(1, 15)]},
    "yulara": {"base": "DS17", "lat": -25.24, "lon": 130.98, "alt": 500, "sistemas": [f"DS{i}" for i in range(15, 22)]},
}
MIN_DIAS_MES = 25
CONFIGS = {"A_RF_RF": ("rf", "rf"), "B_Ridge_Ridge": ("ridge", "ridge")}


def leer_power_mensual(sitio: str) -> pd.DataFrame:
    p = json.load(open(SALIDA / f"power_mensual_{sitio}.json"))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    filas = [(int(k[:4]), int(k[4:]), v) for k, v in p.items() if int(k[4:]) <= 12 and v > 0]
    return pd.DataFrame(filas, columns=["year", "month", "satelite"]).set_index(["year", "month"])


def leer_power_diario(sitio: str) -> pd.DataFrame:
    """Irradiancia global diaria del satélite en W/m² medios (kWh/m²/día × 1000/24). Valores de relleno → NaN."""
    p = json.load(open(SALIDA / f"power_diario_{sitio}.json"))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    s = pd.Series(p, dtype=float)
    s.index = pd.to_datetime(s.index, format="%Y%m%d")
    s[s < 0] = np.nan
    return pd.DataFrame({"date": s.index, "ghi_sat": s.to_numpy() * 1000.0 / 24.0})


def pendiente_desestacionalizada(year, month, y) -> float:
    """Pendiente en %/año sobre la media, con un efecto fijo por mes del año."""
    year, month, y = (np.asarray(v, dtype=float) for v in (year, month, y))
    tau = year + (month - 0.5) / 12
    X = np.column_stack([tau - tau.mean()] + [(month == m).astype(float) for m in range(1, 13)])
    b = np.linalg.lstsq(X, y, rcond=None)[0][0]
    return float(100 * b / y.mean())


def contraste_sitio(sitio: str) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    info = EMPLAZAMIENTOS[sitio]
    p = esp.leer_panel(info["base"], "revisada")
    est = p.groupby(["year", "month"]).agg(n=("date", "size"), estacion=("ghi_mean", lambda x: x.mean() * 24 / 1000))
    t = leer_power_mensual(sitio).join(est, how="inner")
    t = t[t.n >= MIN_DIAS_MES].reset_index()
    t["cociente"] = t.estacion / t.satelite
    anual = t.groupby("year").agg(meses=("n", "size"), estacion=("estacion", "mean"), satelite=("satelite", "mean"))
    anual["cociente"] = anual.estacion / anual.satelite
    anual.insert(0, "emplazamiento", sitio)

    idx = p.set_index("date")
    tiempos = pd.date_range(idx.index.min(), idx.index.max() + pd.Timedelta(days=1), freq="10min", tz="Australia/Darwin", inclusive="left")
    loc = pvlib.location.Location(info["lat"], info["lon"], tz="Australia/Darwin", altitude=info["alt"])
    cs = loc.get_clearsky(tiempos, model="haurwitz")["ghi"]
    cs_d = cs.groupby(cs.index.tz_localize(None).floor("D")).mean()
    idx["k"] = idx["ghi_mean"] / cs_d.reindex(idx.index)
    g = idx.groupby("year")["k"]
    cielo = pd.DataFrame({"n_dias": g.size(), "mediana": g.median(), "p90": g.quantile(0.90), "p95": g.quantile(0.95)})
    cielo.insert(0, "emplazamiento", sitio)
    m = idx.groupby([idx.index.year, idx.index.month])["k"].agg(n="size", p90=lambda x: x.quantile(0.9))
    m = m[m.n >= MIN_DIAS_MES].reset_index(names=["year", "month"])

    tend = [
        {"emplazamiento": sitio, "serie": nombre, "n_meses": len(d), "pendiente_pct_anio": pendiente_desestacionalizada(d.year, d.month, d[col])}
        for nombre, d, col in (
            ("estacion", t, "estacion"), ("satelite", t, "satelite"), ("cociente_estacion_satelite", t, "cociente"),
            ("p90_mensual_indice_cielo_claro", m, "p90"),
        )
    ]
    return anual.reset_index(), cielo.reset_index(), tend


def ajustes(sistemas: list[str]) -> pd.DataFrame:
    guardados = esp.leer_resultados()
    guardados = guardados[guardados.especificacion == "revisada"].set_index(["system", "config"])
    filas = []
    for sitio, info in EMPLAZAMIENTOS.items():
        sat = leer_power_diario(sitio)
        for s in [x for x in info["sistemas"] if x in sistemas]:
            panel = esp.leer_panel(s, "revisada").merge(sat, on="date", how="left")
            muestra = panel.dropna(subset=pipeline.FEATURES + ["ghi_sat", "energy_kwh", "year"])
            for config, (ly, ld) in CONFIGS.items():
                r = pipeline.estimar_dml(muestra, features=["ghi_sat", "temp_mean", "rainfall"], learner_y=ly, learner_d=ld)
                ref = guardados.loc[(s, config)]
                filas.append({
                    "system": s, "config": config, "n_obs": r["n_obs"], "n_obs_estacion": int(ref["n_obs"]),
                    "plr_estacion": ref["plr_pct"], "plr_satelite": r["plr_pct"], "diferencia": r["plr_pct"] - ref["plr_pct"],
                    "r2_energia_estacion": ref["r2_nuisance_y"], "r2_energia_satelite": r["r2_nuisance_y"],
                    "r2_tiempo_satelite": r["r2_nuisance_d"],
                    "correlacion_diaria_ghi": float(muestra["ghi_mean"].corr(muestra["ghi_sat"])),
                })
            print(f"[{s}] listo", flush=True)
    return pd.DataFrame(filas)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sistemas", nargs="*", default=list(pipeline.SYSTEMS))
    parser.add_argument("--sin-ajustes", action="store_true")
    args = parser.parse_args()

    anuales, cielos, tendencias = [], [], []
    for sitio in EMPLAZAMIENTOS:
        a, c, t = contraste_sitio(sitio)
        anuales.append(a), cielos.append(c), tendencias.extend(t)
    pd.concat(anuales).to_csv(SALIDA / "cociente_anual.csv", index=False)
    pd.concat(cielos).to_csv(SALIDA / "indice_cielo_claro_anual.csv", index=False)
    pd.DataFrame(tendencias).to_csv(SALIDA / "tendencias.csv", index=False)
    print(pd.DataFrame(tendencias).round(3).to_string(index=False))
    if not args.sin_ajustes:
        tabla = ajustes(args.sistemas)
        tabla.to_csv(SALIDA / "tasas_irradiancia_satelite.csv", index=False)
        print(tabla.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

