"""WP6: pérdida conocida inyectada en los datos reales; cadena completa de RdTools y los tres estimadores propios.

Para cada sistema (caso ``poa55`` de RdTools) y cada inyección (base, lineal_05, lineal_1, salto, parada, parada_total):

  - RdTools: la potencia de cinco minutos se multiplica por el factor y se repite la cadena completa
    (``prepare_rdtools_frame``, estimación de la potencia nominal si el dataset no la trae, ``TrendAnalysis``,
    ``sensor_analysis``), con las mismas funciones y argumentos que ``scripts/wp6_rdtools_intervalos.py``.
  - Estimadores propios (panel revisado restringido a los años seleccionados por RdTools): la energía diaria se
    multiplica por el mismo factor evaluado por fecha; DML RF/RF (C), regresión lineal (L) y contrafactual (media
    diaria, años con >= 200 días), en la unidad común (tasa sobre el nivel inicial, pérdida positiva, %/año).

Salida en --salida (por defecto revision_igpl/resultados/wp6_metodos/rdtools_inyeccion/): inyeccion.csv,
descriptivos_anuales.csv, LEEME.md y parciales/ (reanudable por sistema).

Uso:
    .venv/Scripts/python.exe scripts/wp6_rdtools_inyeccion.py [--sistemas DS1 DS2 DS3 DS4 DS17] [--salida RUTA]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from pandas.errors import Pandas4Warning  # noqa: E402
from rdtools.analysis_chains import TrendAnalysis  # noqa: E402

from soco_pv.config import load_config  # noqa: E402
from soco_pv.inputs import load_and_regularize_dataset  # noqa: E402
from soco_pv.rdtools_analysis.analysis import (  # noqa: E402
    _estimate_power_rating_kw,
    _temperature_model_parameters,
    prepare_rdtools_frame,
)
from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import base, contrafactual_panel as cfp, especificacion as esp  # noqa: E402
from soco_pv.revision.unidad_comun import tasas  # noqa: E402

warnings.filterwarnings("ignore", category=Pandas4Warning)
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

WP6 = ROOT / "revision_igpl" / "resultados" / "wp6_metodos"
SALIDA_DEFECTO = WP6 / "rdtools_inyeccion"
CORRIDAS = [
    (ROOT / "config" / "revision_alice_springs_2011_2021.json", WP6 / "alice_springs_2011_2021"),
    (ROOT / "config" / "revision_yulara_2016_2021.json", WP6 / "yulara_2016_2021"),
]
CASO = "poa55"
CONFIG = "A_RF_RF"
MIN_DIAS_CF = 200
TOL = 1e-9
DIAS_ANO = 365.25
INYECCIONES = ["base", "lineal_05", "lineal_1", "salto", "parada", "parada_total"]
FACTOR_SALTO = 0.85
FACTOR_PARADA = 0.30
DIAS_PARADA = 270
FRAC_PARADA = 0.6
FACTOR_PARADA_TOTAL = 0.01
INI_PARADA_TOTAL = pd.Timestamp("2020-06-01")
FIN_PARADA_TOTAL = pd.Timestamp("2020-11-30")  # incluido


def cargar_contexto():
    """dataset_id -> (analysis, dataset, resumen de la corrida guardada)."""
    ctx = {}
    for cfg, carpeta in CORRIDAS:
        analysis, datasets = load_config(cfg)
        resumen = pd.read_csv(carpeta / "rdtools_summary.csv", float_precision="round_trip")
        for d in datasets:
            ctx[d.id] = (analysis, d, resumen[resumen["dataset_id"] == d.id])
    return ctx


def parametros_tiempo(anos: list[int]) -> dict:
    """t0, t1, T y los días de salto y de parada (hora local, sin zona: se trabaja con la hora de pared del índice)."""
    t0 = pd.Timestamp(year=min(anos), month=1, day=1)
    t1 = pd.Timestamp(year=max(anos) + 1, month=1, day=1)
    T = (t1 - t0).days / DIAS_ANO
    dia_salto = (t0 + pd.Timedelta(days=T / 2 * DIAS_ANO)).normalize()
    dia_parada = (t0 + pd.Timedelta(days=FRAC_PARADA * T * DIAS_ANO)).normalize()
    return {"t0": t0, "t1": t1, "T": T, "dia_salto": dia_salto, "dia_parada": dia_parada}


def factor(nombre: str, marcas: pd.DatetimeIndex, p: dict, diario: bool) -> np.ndarray:
    """Factor multiplicativo en cada marca (hora local sin zona). ``diario``: marcas = fecha a las 00:00; los lineales
    se evalúan al mediodía. Los umbrales de los escalones son siempre límites de día."""
    if nombre == "base":
        return np.ones(len(marcas))
    dia = marcas.normalize()
    if nombre in ("lineal_05", "lineal_1"):
        ref = marcas + pd.Timedelta(hours=12) if diario else marcas
        tau = (ref - p["t0"]) / pd.Timedelta(days=1) / DIAS_ANO
        tasa = 0.005 if nombre == "lineal_05" else 0.01
        return 1.0 - tasa * np.asarray(tau, dtype=float)
    if nombre == "salto":
        return np.where(dia >= p["dia_salto"], FACTOR_SALTO, 1.0)
    if nombre == "parada":
        fin = p["dia_parada"] + pd.Timedelta(days=DIAS_PARADA)
        return np.where((dia >= p["dia_parada"]) & (dia < fin), FACTOR_PARADA, 1.0)
    if nombre == "parada_total":
        return np.where((dia >= INI_PARADA_TOTAL) & (dia <= FIN_PARADA_TOTAL), FACTOR_PARADA_TOTAL, 1.0)
    raise ValueError(nombre)


def cadena_rdtools(dataset, analysis, caso, regular: pd.DataFrame):
    """Misma construcción que ``procesar_sistema`` de wp6_rdtools_intervalos.py. Devuelve (trend, anos, potencia)."""
    rd_frame, anos = prepare_rdtools_frame(dataset, regular, caso, analysis)
    if len(anos) < 2:
        raise RuntimeError(f"{dataset.id}: menos de dos años seleccionados ({anos})")
    gamma_pdc = dataset.gamma_pdc or analysis.rdtools_default_gamma_pdc
    modelo_t = dataset.temperature_model or analysis.rdtools_default_temperature_model
    potencia = dataset.power_dc_rated_kw or _estimate_power_rating_kw(rd_frame["power_kw"])
    viento = rd_frame["wind_speed"].copy()
    if viento.notna().any():
        viento = viento.fillna(float(viento.median()))
    else:
        viento = viento.fillna(1.0)
    trend = TrendAnalysis(
        pv=rd_frame["power_kw"], poa_global=rd_frame["poa_global"],
        temperature_ambient=rd_frame["temp_air_c"], gamma_pdc=gamma_pdc,
        aggregation_freq="D", windspeed=viento,
        temperature_model=_temperature_model_parameters(modelo_t),
        power_dc_rated=potencia,
    )
    trend.sensor_analysis()
    return trend, anos, float(potencia)


def referencia_factor(sub: pd.DataFrame, fac: np.ndarray) -> float:
    """Tasa del propio factor: recta de MCO del factor diario sobre el año normalizado, referida a su nivel inicial."""
    d = sub.assign(_f=fac).dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"])
    anos = d["year"].to_numpy(dtype=float)
    span = float(anos.max() - anos.min())
    D = (anos - anos.min()) / span
    y = d["_f"].to_numpy(dtype=float)
    pend = float(np.polyfit(D, y, 1)[0])
    return float(-(pend / span) / (y.mean() - pend * D.mean()) * 100.0)


def estimadores_propios(sub: pd.DataFrame, nombre: str, p: dict) -> dict:
    """C, L (unidad común) y CF sobre el panel con la energía multiplicada por el factor diario."""
    marcas = pd.DatetimeIndex(sub["date"])
    fac = factor(nombre, marcas, p, diario=True)
    sub_iny = sub.copy()
    sub_iny["energy_kwh"] = sub_iny["energy_kwh"] * fac
    r = base.ejecutar_configuracion(sub_iny, CONFIG)
    t = tasas(r["diagnostics_df"])
    pred = cfp.predicciones_cruzadas(sub_iny, min_dias=MIN_DIAS_CF, n_jobs=1)
    anos_cf = sorted(a for a, n in cfp.dias_por_anio(sub_iny).items() if n >= MIN_DIAS_CF)
    if len(anos_cf) >= 2:
        cf = cfp.tasa_contrafactual(pred, anos_cf, "media")["tasa"]
        motivo = ""
    else:
        cf, motivo = np.nan, f"menos de dos años con al menos {MIN_DIAS_CF} días: {anos_cf}"
    return {"C": t["plr_C_inicial"], "L": t["plr_L_inicial"], "CF": cf,
            "referencia_factor": referencia_factor(sub, fac),
            "n_dias_panel": int(len(r["diagnostics_df"])), "motivo": motivo}


def procesar_sistema(ds: str, dataset_id: str, ctx, conj_anos: pd.DataFrame):
    analysis, dataset, resumen = ctx[dataset_id]
    caso = next(c for c in analysis.rdtools_cases if c.name == CASO)
    guardada = resumen[resumen["rdtools_case"] == CASO]
    if len(guardada) != 1 or guardada.iloc[0]["status"] != "ok":
        raise RuntimeError(f"{ds}: rdtools_summary.csv no tiene una fila ok para {CASO}")
    g = guardada.iloc[0]
    regular = load_and_regularize_dataset(dataset, analysis)
    tz = regular.index.tz
    print(f"{ds}: índice regular {len(regular)} filas, zona horaria {tz}", flush=True)

    panel = esp.leer_panel(ds, "revisada")
    filas, descr = [], []
    base_rd = None
    anos_base = None
    p = None
    for nombre in INYECCIONES:
        t_ini = time.time()
        if nombre == "parada_total" and anos_base is not None and 2020 not in anos_base:
            filas.append({"system": ds, "dataset_id": dataset_id, "inyeccion": nombre, "anos": json.dumps(anos_base),
                          "dia_salto": str(p["dia_salto"].date()), "dia_parada": str(p["dia_parada"].date()),
                          "T": p["T"], "motivo": "2020 no está entre los años seleccionados del sistema"})
            continue
        if nombre == "base":
            iny = regular
        else:
            iny = regular.copy()
            idx = iny.index.tz_localize(None) if tz is not None else iny.index
            iny["power_kw"] = iny["power_kw"] * factor(nombre, pd.DatetimeIndex(idx), p, diario=False)
        trend, anos, potencia = cadena_rdtools(dataset, analysis, caso, iny)
        if nombre == "base":
            if json.loads(g["selected_years"]) != anos:
                raise RuntimeError(f"{ds}: años base {anos} distintos a los guardados {g['selected_years']}")
            p50 = float(trend.results["sensor"]["yoy_degradation"]["p50_rd"])
            dif_rd = abs(p50 - g["rd_pct_per_year"]) / abs(g["rd_pct_per_year"])
            np.testing.assert_allclose(p50, g["rd_pct_per_year"], rtol=TOL, atol=0,
                                       err_msg=f"{ds}: p50_rd != rd_pct_per_year guardado")
            anos_base = anos
            p = parametros_tiempo(anos)
        elif anos != anos_base:
            raise RuntimeError(f"{ds} {nombre}: los años seleccionados cambian: {anos} vs base {anos_base}")
        yoy = trend.results["sensor"]["yoy_degradation"]
        serie = trend.sensor_aggregated_performance
        tasa = -float(yoy["p50_rd"])
        if nombre == "base":
            base_rd = tasa
        fila = {"system": ds, "dataset_id": dataset_id, "inyeccion": nombre,
                "rd_tasa": tasa, "rd_cambio": tasa - base_rd,
                "rd_n_yoy": int(len(yoy["calc_info"]["YoY_values"])), "rd_dias_validos": int(serie.notna().sum()),
                "rd_potencia_nominal": potencia, "anos": json.dumps(anos),
                "dia_salto": str(p["dia_salto"].date()), "dia_parada": str(p["dia_parada"].date()), "T": p["T"]}
        v = serie.dropna()
        for ano, x in v.groupby(v.index.year):
            descr.append({"system": ds, "inyeccion": nombre, "ano": int(ano), "n_dias_validos": int(len(x)),
                          "mediana_normalizado": float(x.median())})

        sub = panel[panel["year"].isin(anos)]
        prop = estimadores_propios(sub, nombre, p)
        if nombre == "base":
            ref = conj_anos[(conj_anos["system"] == ds) & (conj_anos["conjunto"] == "rdtools_poa55")
                            & (conj_anos["irradiancia"] == "estacion")].iloc[0]
            dif_c = abs(prop["C"] - ref["plr_C_inicial"]) / abs(ref["plr_C_inicial"])
            dif_l = abs(prop["L"] - ref["plr_L_inicial"]) / abs(ref["plr_L_inicial"])
            print(f"  [{ds}] comprobaciones base: rd {dif_rd:.2e}, C {dif_c:.2e}, L {dif_l:.2e}", flush=True)
            np.testing.assert_allclose(prop["C"], ref["plr_C_inicial"], rtol=TOL, atol=0, err_msg=f"{ds}: C base")
            np.testing.assert_allclose(prop["L"], ref["plr_L_inicial"], rtol=TOL, atol=0, err_msg=f"{ds}: L base")
            fila.update(chk_rd_dif_rel=dif_rd, chk_C_dif_rel=dif_c, chk_L_dif_rel=dif_l)
            base_prop = prop
        fila.update({k: prop[k] for k in ("C", "L", "CF", "referencia_factor", "n_dias_panel", "motivo")})
        for k in ("C", "L", "CF"):
            fila[f"{k}_cambio"] = prop[k] - base_prop[k]
        filas.append(fila)
        print(f"{ds} {nombre}: rd {tasa:.4f} (cambio {fila['rd_cambio']:.4f}), C {prop['C']:.4f}, L {prop['L']:.4f}, "
              f"CF {prop['CF']:.4f}, ref {prop['referencia_factor']:.4f} ({time.time() - t_ini:.0f} s)", flush=True)
    return pd.DataFrame(filas), pd.DataFrame(descr)


LEEME = """# Pérdida conocida inyectada en RdTools y en los tres estimadores propios (WP6)

Generado por `scripts/wp6_rdtools_inyeccion.py`. Regenerar:

    .venv/Scripts/python.exe scripts/wp6_rdtools_inyeccion.py --sistemas {sistemas}

Reanudable por sistema: si existen `parciales/<DSk>_inyeccion.csv` y `parciales/<DSk>_descriptivos.csv` no se
recalcula (borrarlos para repetir). Caso `poa55` de RdTools; panel `revisada`; DML `A_RF_RF`.

## Archivos

- `inyeccion.csv`: una fila por (system, inyeccion). Tasas en pérdida positiva, %/año.
  - `rd_tasa` = -p50_rd de RdTools tras multiplicar la potencia de cinco minutos por el factor y repetir la cadena
    completa (incluida la estimación de la potencia nominal si el dataset no la trae); `rd_cambio` = inyectada - base.
    `rd_n_yoy`: comparaciones interanuales; `rd_dias_validos`: días no ausentes de `trend.sensor_aggregated_performance`;
    `rd_potencia_nominal`: la usada en `TrendAnalysis`.
  - `C`, `L`, `CF`: DML RF/RF, regresión lineal y contrafactual (media diaria, años con >= 200 días) sobre el panel
    revisado restringido a los años de RdTools con la energía diaria multiplicada por el factor diario. `C` y `L` son
    `plr_C_inicial` y `plr_L_inicial` de `unidad_comun.tasas` (tasa sobre el nivel inicial). `*_cambio` = inyectada - base.
  - `referencia_factor`: sobre los días del panel con covariables y energía presentes, `y` = factor diario,
    `D` = año normalizado `(year - min)/(max - min)`, `pend` = pendiente de MCO de `y` sobre `D`;
    `-(pend/span)/(mean(y) - pend*mean(D))*100`, con `span` = max(year) - min(year).
  - `n_dias_panel`: días de la tabla de DML; `anos`: años seleccionados por RdTools (JSON); `dia_salto`, `dia_parada`,
    `T`: parámetros de la inyección del sistema; `motivo`: explica una fila vacía.
  - `chk_rd_dif_rel`, `chk_C_dif_rel`, `chk_L_dif_rel` (solo fila base): diferencia relativa con `rdtools_summary.csv`
    (`rd_pct_per_year`) y con `mismos_anos.csv` (fila `rdtools_poa55`, `estacion`: `plr_C_inicial`, `plr_L_inicial`).
- `descriptivos_anuales.csv`: por (system, inyeccion, ano), días válidos y mediana del rendimiento normalizado diario.
- `parciales/`: resultados por sistema.

## Fechas y factores

Hora local del índice (sin zona horaria si el índice la tiene: se usa la hora de pared). `t0` = 1 de enero del primer
año seleccionado; `t1` = 1 de enero del año siguiente al último seleccionado; `T = (t1 - t0).days / 365,25`;
`tau = (marca - t0) en días con fracción / 365,25`.

- `lineal_05`: `1 - 0,005 tau`; `lineal_1`: `1 - 0,01 tau`. En el panel diario, `tau` del mediodía (fecha + 12 h).
- `salto`: 0,85 desde `dia_salto = (t0 + T/2 años)` truncado a día (años = 365,25 días); 1 antes.
- `parada`: 0,30 durante 270 días desde `dia_parada = (t0 + 0,6 T años)` truncado a día (el día `dia_parada` es el
  primero; el último es `dia_parada + 269`); 1 fuera.
- `parada_total`: 0,01 del 1 de junio al 30 de noviembre de 2020 incluido; 1 fuera. Si 2020 no está entre los años
  seleccionados, fila vacía con `motivo`.
- Los umbrales son límites de día, iguales en la cadena de cinco minutos y en el panel diario.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sistemas", nargs="*", default=["DS1", "DS2", "DS3", "DS4", "DS17"])
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    args = ap.parse_args()
    salida = args.salida if args.salida.is_absolute() else ROOT / args.salida
    (salida / "parciales").mkdir(parents=True, exist_ok=True)
    print(f"Orden: wp6_rdtools_inyeccion.py --sistemas {' '.join(args.sistemas)} --salida {salida}", flush=True)

    mapa = pd.read_csv(WP6 / "comparacion_conjunta.csv", usecols=["system", "dataset_id"]).set_index("system")["dataset_id"]
    conj_anos = pd.read_csv(WP6 / "mismos_anos.csv", float_precision="round_trip")
    ctx = cargar_contexto()
    t_total = time.time()
    for ds in args.sistemas:
        p_iny = salida / "parciales" / f"{ds}_inyeccion.csv"
        p_des = salida / "parciales" / f"{ds}_descriptivos.csv"
        if p_iny.exists() and p_des.exists():
            print(f"{ds}: parcial ya guardado, se omite", flush=True)
            continue
        t0 = time.time()
        iv, de = procesar_sistema(ds, mapa[ds], ctx, conj_anos)
        de.to_csv(p_des, index=False, float_format="%.17g")
        iv.to_csv(p_iny, index=False, float_format="%.17g")
        print(f"{ds}: terminado en {time.time() - t0:.0f} s", flush=True)

    def _montar(sufijo: str, nombre: str, orden: list[str]) -> pd.DataFrame:
        trozos = [pd.read_csv(salida / "parciales" / f"{ds}_{sufijo}.csv", float_precision="round_trip")
                  for ds in args.sistemas]
        df = pd.concat(trozos, ignore_index=True)
        df["_i"] = df["inyeccion"].map({n: i for i, n in enumerate(INYECCIONES)})
        df = df.sort_values(orden, kind="stable").drop(columns="_i")
        df.to_csv(salida / nombre, index=False, float_format="%.17g")
        return df

    iv = _montar("inyeccion", "inyeccion.csv", ["_i"])  # orden estable: por sistema (orden de --sistemas) e inyección
    iv = pd.concat([iv[iv["system"] == ds] for ds in args.sistemas], ignore_index=True)
    iv["_i"] = iv["inyeccion"].map({n: i for i, n in enumerate(INYECCIONES)})
    iv = iv.sort_values(["_i"], kind="stable").drop(columns="_i")
    iv = pd.concat([iv[iv["system"] == ds] for ds in args.sistemas], ignore_index=True)
    iv.to_csv(salida / "inyeccion.csv", index=False, float_format="%.17g")
    de = _montar("descriptivos", "descriptivos_anuales.csv", ["_i", "ano"])
    de = pd.concat([de[de["system"] == ds] for ds in args.sistemas], ignore_index=True)
    de.to_csv(salida / "descriptivos_anuales.csv", index=False, float_format="%.17g")
    (salida / "LEEME.md").write_text(LEEME.format(sistemas=" ".join(args.sistemas)), encoding="utf-8")
    print(f"inyeccion.csv: {len(iv)} filas; descriptivos_anuales.csv: {len(de)} filas; "
          f"tiempo total {time.time() - t_total:.0f} s", flush=True)


if __name__ == "__main__":
    main()

