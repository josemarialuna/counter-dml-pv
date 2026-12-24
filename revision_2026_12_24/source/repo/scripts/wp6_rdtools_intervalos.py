"""WP6: intervalos de RdTools al 95 % y descriptivos anuales de su serie normalizada.

Reconstruye el análisis de sensores de RdTools exactamente como
``soco_pv.rdtools_analysis.analysis.run_rdtools_analysis`` (mismas funciones
importadas, mismos argumentos de ``TrendAnalysis``), comprueba que la tasa y los
años coinciden con los ``rdtools_summary.csv`` ya guardados y, sobre la serie
diaria normalizada (``trend.sensor_aggregated_performance``), calcula:

  - simple68, simple95: remuestreo simple de RdTools (semilla 42 de numpy);
  - bloques30_95, bloques90_95: remuestreo circular por bloques al 95 %, 1.000
    repeticiones y semilla 42 (función propia, ver ``intervalo_bloques``).

Escribe en --salida (por defecto revision_igpl/resultados/wp6_metodos/rdtools_intervalos/):
intervalos.csv, descriptivos_anuales.csv, serie_diaria/, parciales/ y LEEME.md.

Uso:
    .venv/Scripts/python.exe scripts/wp6_rdtools_intervalos.py [--sistemas DS10 DS15 ...] [--salida RUTA]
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

import rdtools  # noqa: E402
from pandas.errors import Pandas4Warning  # noqa: E402
from rdtools import degradation as deg  # noqa: E402
from rdtools.analysis_chains import TrendAnalysis  # noqa: E402
from rdtools.bootstrap import (  # noqa: E402
    _construct_confidence_intervals,
    _make_time_series_bootstrap_samples,
)

from soco_pv.config import load_config  # noqa: E402
from soco_pv.inputs import load_and_regularize_dataset  # noqa: E402
from soco_pv.rdtools_analysis.analysis import (  # noqa: E402
    _estimate_power_rating_kw,
    _temperature_model_parameters,
    prepare_rdtools_frame,
)

warnings.filterwarnings("ignore", category=Pandas4Warning)

WP6 = ROOT / "revision_igpl" / "resultados" / "wp6_metodos"
SALIDA_DEFECTO = WP6 / "rdtools_intervalos"
# (configuración, carpeta de las corridas guardadas)
CORRIDAS = [
    (ROOT / "config" / "revision_alice_springs_2011_2021.json", WP6 / "alice_springs_2011_2021"),
    (ROOT / "config" / "revision_yulara_2016_2021.json", WP6 / "yulara_2016_2021"),
]
SEMILLA = 42
REPETICIONES = 1000
MODOS = ["simple68", "simple95", "bloques30_95", "bloques90_95"]


def intervalo_bloques(serie: pd.Series, bloque: int, confianza: float = 95,
                      semilla: int = SEMILLA, repeticiones: int = REPETICIONES):
    """Rama ``circular_block`` de ``rdtools.degradation.degradation_year_on_year`` con semilla.

    Reproduce, de rdtools 3.1.1 (degradation.py), las líneas 231-234 (orden y
    nombres), 250-259 (frecuencia fija y bloque <= un tercio), 261-267
    (recentrado con la mediana robusta del primer año), 269-296 (pares
    interanuales y mediana, que se delega en la propia función pública con
    ``uncertainty_method=None``) y 320-353 (tendencia
    ``1 + Rd/100/365 * índice * días_por_índice``, remuestreo y percentiles). La
    única diferencia con la función pública es ``bootstrap_seed=semilla`` en
    ``_make_time_series_bootstrap_samples`` (bootstrap.py, líneas 17-71), que la
    función pública no expone, y que ``reps`` es un parámetro.

    Devuelve (tasa_central, (inf, sup)) en el signo original de RdTools.
    """
    s = serie.copy().sort_index()
    s.name = "energy"
    s.index.name = "dt"
    freq = pd.infer_freq(s.index)
    if freq is None:
        raise ValueError("la serie no tiene frecuencia fija")
    if bloque > len(s) / 3:
        raise ValueError("el bloque supera un tercio de la serie")

    # Recentrado y tasa central: misma ruta que la función pública
    start = s.index[0]
    renorm = rdtools.utilities.robust_median(s[start:start + pd.Timedelta("364D")])
    rd_pct = deg.degradation_year_on_year(s.copy(), uncertainty_method=None)

    df = s.reset_index()
    df["energy"] = df["energy"] / renorm
    n = len(df)
    indice = np.arange(n)
    dias_por_indice = (df.dt.iloc[-1] - df.dt.iloc[0]).days / n
    tendencia = 1 + (rd_pct / 100 / 365.0 * indice * dias_por_indice)
    tendencia = pd.Series(index=df.dt, data=tendencia)

    muestras = _make_time_series_bootstrap_samples(
        df.set_index("dt")["energy"], tendencia,
        sample_nr=repeticiones, block_length=bloque, bootstrap_seed=semilla,
    )
    ic, _, _ = _construct_confidence_intervals(
        muestras, deg.degradation_year_on_year,
        exceedance_prob=95, confidence_level=confianza,
        recenter=False, uncertainty_method="none",
    )
    return float(rd_pct), (float(ic[0]), float(ic[1]))


def _perdida(ic) -> tuple[float, float]:
    """Pérdida positiva: se cambia el signo y se intercambian los extremos."""
    return float(-ic[1]), float(-ic[0])


def cargar_contexto():
    """dataset_id -> (analysis, dataset, resumen de la corrida guardada)."""
    ctx = {}
    for cfg, carpeta in CORRIDAS:
        analysis, datasets = load_config(cfg)
        resumen = pd.read_csv(carpeta / "rdtools_summary.csv", float_precision="round_trip")
        for d in datasets:
            ctx[d.id] = (analysis, d, resumen[resumen["dataset_id"] == d.id])
    return ctx


def procesar_sistema(ds: str, dataset_id: str, ctx, salida: Path):
    analysis, dataset, resumen = ctx[dataset_id]
    regular = load_and_regularize_dataset(dataset, analysis)
    filas, descr = [], []
    for caso in analysis.rdtools_cases:
        t0 = time.time()
        guardada = resumen[resumen["rdtools_case"] == caso.name]
        if len(guardada) != 1:
            raise RuntimeError(f"{ds} {caso.name}: se esperaba una fila en rdtools_summary.csv, hay {len(guardada)}")
        g = guardada.iloc[0]
        base = {"system": ds, "dataset_id": dataset_id, "caso": caso.name}

        rd_frame, anos = prepare_rdtools_frame(dataset, regular, caso, analysis)
        if len(anos) < 2:
            if g["status"] != "skipped" or json.loads(g["selected_years"]) != anos:
                raise RuntimeError(f"{ds} {caso.name}: omitido aquí pero no en rdtools_summary.csv")
            filas.append({**base, "status": "skipped",
                          "motivo": "Fewer than two years passed the rdtools coverage thresholds.",
                          "anos": json.dumps(anos)})
            print(f"{ds} {caso.name}: skipped ({time.time() - t0:.1f} s)", flush=True)
            continue
        if g["status"] != "ok":
            raise RuntimeError(f"{ds} {caso.name}: el resumen guardado tiene status {g['status']}")
        if json.loads(g["selected_years"]) != anos:
            raise RuntimeError(f"{ds} {caso.name}: años distintos a los guardados {g['selected_years']} vs {anos}")

        # Misma construcción que run_rdtools_analysis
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
        yoy = trend.results["sensor"]["yoy_degradation"]
        p50 = float(yoy["p50_rd"])
        np.testing.assert_allclose(p50, g["rd_pct_per_year"], rtol=1e-9,
                                   err_msg=f"{ds} {caso.name}: p50_rd != rd_pct_per_year guardado")

        serie = trend.sensor_aggregated_performance.copy()
        (salida / "serie_diaria").mkdir(parents=True, exist_ok=True)
        s_out = serie.rename("normalizado").rename_axis("date").reset_index()
        s_out["date"] = s_out["date"].astype(str)
        s_out.to_csv(salida / "serie_diaria" / f"{ds}__{caso.name}.csv", index=False, float_format="%.17g")

        validos = int(serie.notna().sum())
        regular_idx = pd.infer_freq(serie.index) is not None
        serie_reg = serie if regular_idx else serie.asfreq("D")
        tasa_reg = float(deg.degradation_year_on_year(serie_reg.copy(), uncertainty_method=None))
        fila = {
            **base, "status": "ok", "motivo": "", "anos": json.dumps(anos),
            "tasa": -p50, "n_dias_validos": validos,
            "n_dias_ausentes": int(serie_reg.isna().sum()),
            "n_yoy": int(len(yoy["calc_info"]["YoY_values"])),
            "indice_regular": bool(regular_idx), "tasa_regularizada": -tasa_reg,
            "ic_guardado_inf": -float(g["rd_ci_high_pct"]), "ic_guardado_sup": -float(g["rd_ci_low_pct"]),
        }

        # Simple: semilla de numpy antes de cada llamada
        yoy_vals = None
        for modo, nivel in (("simple68", 68.2), ("simple95", 95)):
            np.random.seed(SEMILLA)
            rd, ic, info = deg.degradation_year_on_year(serie.copy(), confidence_level=nivel)
            np.testing.assert_allclose(rd, p50, rtol=1e-9, err_msg=f"{ds} {caso.name} {modo}: tasa central cambia")
            fila[f"ic_{modo}_inf"], fila[f"ic_{modo}_sup"] = _perdida(ic)
            if modo == "simple68":
                yoy_vals = info["YoY_values"]

        # Bloques
        for modo, bloque in (("bloques30_95", 30), ("bloques90_95", 90)):
            if bloque > len(serie_reg) / 3:
                fila[f"ic_{modo}_inf"] = fila[f"ic_{modo}_sup"] = np.nan
                fila[f"motivo_{modo}"] = f"bloque {bloque} > un tercio de la serie ({len(serie_reg)} días)"
                continue
            rd, ic = intervalo_bloques(serie_reg, bloque)
            objetivo = p50 if regular_idx else tasa_reg
            np.testing.assert_allclose(rd, objetivo, rtol=1e-9,
                                       err_msg=f"{ds} {caso.name} {modo}: tasa central cambia")
            fila[f"ic_{modo}_inf"], fila[f"ic_{modo}_sup"] = _perdida(ic)
            fila[f"motivo_{modo}"] = ""
        filas.append(fila)

        # Descriptivos anuales
        v = serie.dropna()
        por_ano = v.groupby(v.index.year)
        yoy_ano = yoy_vals.groupby(yoy_vals.index.year)
        for ano in sorted(set(por_ano.groups) | set(yoy_ano.groups)):
            x = por_ano.get_group(ano) if ano in por_ano.groups else pd.Series(dtype=float)
            y = yoy_ano.get_group(ano) if ano in yoy_ano.groups else pd.Series(dtype=float)
            descr.append({**base, "ano": int(ano), "n_dias_validos": int(len(x)),
                          "mediana_normalizado": float(x.median()) if len(x) else np.nan,
                          "media_normalizado": float(x.mean()) if len(x) else np.nan,
                          "n_yoy": int(len(y)),
                          "mediana_yoy": float(y.median()) if len(y) else np.nan})
        print(f"{ds} {caso.name}: ok, tasa {-p50:.4f}, regular={regular_idx} ({time.time() - t0:.1f} s)", flush=True)
    return pd.DataFrame(filas), pd.DataFrame(descr)


LEEME = """# Intervalos de RdTools y descriptivos de su serie normalizada (WP6)

Generado por `scripts/wp6_rdtools_intervalos.py`. Regenerar (sistemas y carpeta opcionales):

    .venv/Scripts/python.exe scripts/wp6_rdtools_intervalos.py [--sistemas DS10 DS15 ...] [--salida RUTA]

Es reanudable por sistema: si `parciales/<DSk>_intervalos.csv` existe, no se recalcula (borrarlo para repetir).

## Archivos

- `intervalos.csv`: una fila por (system, caso). `tasa` es pérdida positiva en %/ano (= -`p50_rd`).
  `ic_<modo>_inf/sup` son los extremos de la pérdida (se cambia el signo y se intercambian los extremos).
  Modos: `simple68` (remuestreo simple, 68,2 %, semilla 42 de numpy; es el valor por defecto de RdTools),
  `simple95`, `bloques30_95` y `bloques90_95` (circular por bloques, 95 %, 1.000 repeticiones, semilla 42).
  `ic_guardado_inf/sup` vienen de `rdtools_summary.csv` (68,2 % sin semilla). `indice_regular` indica si la serie
  diaria tiene frecuencia fija; si no, los intervalos por bloques se calculan sobre `serie.asfreq("D")` y su tasa
  central es `tasa_regularizada`. `n_dias_ausentes` cuenta los NaN de la serie regularizada.
  `motivo_bloques*` explica un intervalo vacío.
- `descriptivos_anuales.csv`: por sistema, caso y ano, dias validos y mediana/media del rendimiento normalizado, y
  numero y mediana de comparaciones interanuales (ano de la fecha posterior del par; signo original de RdTools).
- `serie_diaria/<DSk>__<caso>.csv`: la serie normalizada diaria (`trend.sensor_aggregated_performance`).
- `parciales/`: resultados por sistema para reanudar.

## Advertencia

Los intervalos por bloques usan funciones internas de RdTools 3.1.1
(`rdtools.bootstrap._make_time_series_bootstrap_samples` y `_construct_confidence_intervals`) y reproducen la rama
`circular_block` de `degradation_year_on_year` para poder fijar la semilla, que la función pública no admite.
Con otra version de RdTools habria que revisarlo.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sistemas", nargs="*", default=[f"DS{k}" for k in range(1, 22)])
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    args = ap.parse_args()
    salida = args.salida if args.salida.is_absolute() else ROOT / args.salida
    (salida / "parciales").mkdir(parents=True, exist_ok=True)

    mapa = pd.read_csv(WP6 / "comparacion_conjunta.csv", usecols=["system", "dataset_id"]).set_index("system")["dataset_id"]
    ctx = cargar_contexto()
    for ds in args.sistemas:
        p_int = salida / "parciales" / f"{ds}_intervalos.csv"
        p_des = salida / "parciales" / f"{ds}_descriptivos.csv"
        if p_int.exists() and p_des.exists():
            print(f"{ds}: parcial ya guardado, se omite", flush=True)
            continue
        t0 = time.time()
        iv, de = procesar_sistema(ds, mapa[ds], ctx, salida)
        de.to_csv(p_des, index=False, float_format="%.17g")
        iv.to_csv(p_int, index=False, float_format="%.17g")
        print(f"{ds}: terminado en {time.time() - t0:.1f} s", flush=True)

    def _montar(sufijo: str, nombre: str) -> pd.DataFrame:
        trozos = [pd.read_csv(f, float_precision="round_trip") for f in sorted((salida / "parciales").glob(f"*_{sufijo}.csv"))]
        df = pd.concat(trozos, ignore_index=True)
        df["_k"] = df["system"].str.extract(r"(\d+)").astype(int)
        df = df.sort_values(["_k", "caso"] + (["ano"] if "ano" in df else [])).drop(columns="_k")
        df.to_csv(salida / nombre, index=False, float_format="%.17g")
        return df

    iv = _montar("intervalos", "intervalos.csv")
    de = _montar("descriptivos", "descriptivos_anuales.csv")
    (salida / "LEEME.md").write_text(LEEME, encoding="utf-8")
    print(f"intervalos.csv: {len(iv)} filas; descriptivos_anuales.csv: {len(de)} filas", flush=True)


if __name__ == "__main__":
    main()

