"""WP4: estimador interanual de RdTools sobre las series simuladas (2 emplazamientos x 8 escenarios x 200 repeticiones).

Rendimiento normalizado diario = energy_kwh / (k * H * f), con H = max(ghi_mean, 0) * 24 / 1000 de la serie simulada
(en el escenario ``sensor`` lleva la deriva), f = 1 - COEF_TEMPERATURA * (temp_mean - 25) y k la del generador
(``calibrar``). Ausente si H < H_MIN; calendario diario completo (``asfreq("D")``). No se aplica ningún filtro de RdTools.

Uso:
    .venv/Scripts/python.exe scripts/wp4_simulacion_yoy.py [--reps 200] [--salida RUTA]
"""
from __future__ import annotations

import argparse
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
from rdtools import degradation as deg  # noqa: E402

from soco_pv.revision import simulacion as sim  # noqa: E402

warnings.filterwarnings("ignore", category=Pandas4Warning)

BASE = ROOT / "revision_igpl" / "resultados" / "wp4_simulacion"
UC = BASE / "unidad_comun" / "repeticiones_unidad_comun.csv"
SALIDA_DEFECTO = BASE / "yoy"
FMT = "%.17g"


def serie_normalizada(serie: pd.DataFrame, k: float) -> pd.Series:
    h = np.maximum(serie["ghi_mean"].to_numpy(dtype=float), 0.0) * 24.0 / 1000.0
    f = 1.0 - sim.COEF_TEMPERATURA * (serie["temp_mean"].to_numpy(dtype=float) - 25.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        y = serie["energy_kwh"].to_numpy(dtype=float) / (k * h * f)
    y = np.where(h < sim.H_MIN, np.nan, y)
    s = pd.Series(y, index=pd.DatetimeIndex(serie["date"]), name="energy")
    return s.sort_index().asfreq("D")


def tasa_recta_medianas(s: pd.Series) -> float:
    """Recta por MCO sobre la mediana anual (año natural, días válidos) frente al año; -100*pendiente/nivel en el primer año."""
    v = s.dropna()
    med = v.groupby(v.index.year).median()
    x = med.index.to_numpy(dtype=float)
    pendiente, nivel = np.polyfit(x - x.min(), med.to_numpy(dtype=float), 1)
    return float(-100.0 * pendiente / nivel)


def tasas(s: pd.Series) -> tuple[float, float]:
    yoy = -float(deg.degradation_year_on_year(s.copy(), uncertainty_method=None))
    return yoy, tasa_recta_medianas(s)


def comprobar_sin_ruido() -> list[dict]:
    datos = []
    for emp in sim.EMPLAZAMIENTOS:
        k = sim.calibrar(emp).k
        s0 = serie_normalizada(sim.simular(emp, "lineal_0", 0, ruido=False), k)
        v = s0.dropna()
        np.testing.assert_allclose(v.to_numpy(), 1.0, rtol=0, atol=1e-9, err_msg=f"{emp}: lineal_0 sin ruido no vale 1")
        y, r = tasas(s0)
        np.testing.assert_allclose([y, r], 0.0, atol=1e-9, err_msg=f"{emp}: tasas de lineal_0 sin ruido distintas de 0")
        s1 = serie_normalizada(sim.simular(emp, "lineal_1", 0, ruido=False), k)
        y1, r1 = tasas(s1)
        datos.append({"emplazamiento": emp, "n_validos_lineal_0": int(v.size), "tasa_yoy_lineal_0": y, "tasa_recta_lineal_0": r,
                      "tasa_yoy_lineal_1": y1, "tasa_recta_lineal_1": r1,
                      "verdad_total_lineal_1": sim.verdad(emp, "lineal_1")["verdad_total"]})
    return datos


def resumir(rep: pd.DataFrame, uc: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for (emp, esc), g in rep.groupby(["emplazamiento", "escenario"], sort=False):
        u = uc[(uc["emplazamiento"] == emp) & (uc["escenario"] == esc)]
        m = g.merge(u[["rep", "verdad_total_inicial", "verdad_subyacente_inicial", "plr_C_rf_inicial", "plr_L_inicial"]], on="rep", how="left")
        if m["verdad_total_inicial"].isna().any():
            raise RuntimeError(f"{emp} {esc}: repeticiones sin pareja en unidad_comun")
        vt, vs = float(m["verdad_total_inicial"].iloc[0]), float(m["verdad_subyacente_inicial"].iloc[0])
        for est, col in (("yoy", "tasa_yoy"), ("recta_medianas", "tasa_recta_medianas")):
            x = m[col].to_numpy(dtype=float)
            fila = {"emplazamiento": emp, "escenario": esc, "estimador": est, "n_rep": int(len(x)),
                    "verdad_total_inicial": vt, "verdad_subyacente_inicial": vs,
                    "media": float(x.mean()), "mediana": float(np.median(x)), "desv_tipica": float(x.std(ddof=1)),
                    "sesgo_total": float((x - vt).mean()), "rmse_total": float(np.sqrt(((x - vt) ** 2).mean())),
                    "sesgo_subyacente": float((x - vs).mean()), "rmse_subyacente": float(np.sqrt(((x - vs) ** 2).mean())),
                    "frac_mayor_3": float((x > 3).mean()), "frac_mayor_5": float((x > 5).mean()), "frac_mayor_7": float((x > 7).mean())}
            for nom, ref in (("C_rf", "plr_C_rf_inicial"), ("L", "plr_L_inicial")):
                d = x - m[ref].to_numpy(dtype=float)
                a = np.abs(d)
                fila[f"dif_media_con_{nom}"] = float(d.mean())
                fila[f"dif_abs_mediana_con_{nom}"] = float(np.median(a))
                fila[f"dif_abs_p95_con_{nom}"] = float(np.percentile(a, 95))
                fila[f"dif_abs_max_con_{nom}"] = float(a.max())
            filas.append(fila)
    return pd.DataFrame(filas)


LEEME = """# Interanual de RdTools sobre las series simuladas (WP4)

Generado por `scripts/wp4_simulacion_yoy.py`. Regenerar: `.venv/Scripts/python.exe scripts/wp4_simulacion_yoy.py [--reps {reps}] [--salida RUTA]`
(esta corrida: reps={reps}). Un solo proceso; no modifica `pipeline.py`.

Sobre cada serie `sim.simular(emplazamiento, escenario, rep)`:
- H = max(ghi_mean, 0) * 24 / 1000 (la irradiancia que ve el estimador; en `sensor` lleva la deriva);
  f = 1 - COEF_TEMPERATURA * (temp_mean - 25); k = `sim.calibrar(emplazamiento).k`.
- Rendimiento normalizado diario = energy_kwh / (k * H * f); ausente si H < H_MIN (0,5 kWh/m2). Calendario diario completo
  (`asfreq("D")`, los días que faltan quedan ausentes). No se aplica ningún filtro de RdTools.
- `tasa_yoy` = -`rdtools.degradation.degradation_year_on_year(serie, uncertainty_method=None)` con el resto por defecto
  (pérdida positiva, %/año).
- `tasa_recta_medianas`: mediana de los días válidos de cada año natural; recta por mínimos cuadrados de esas medianas sobre
  (año - primer año); tasa = -100 * pendiente / valor de la recta en el primer año. Sin mínimo de días por año (igual que
  `scripts/wp6_rdtools_pendiente_medianas.py`). Pérdida positiva, %/año.
- No se guarda el número de comparaciones interanuales: la función con `uncertainty_method=None` no lo devuelve.

## Archivos
- `repeticiones_yoy.csv`: emplazamiento, escenario, rep, n_dias_validos, tasa_yoy, tasa_recta_medianas ({n} filas).
- `resumen_yoy.csv`: por (emplazamiento, escenario, estimador in {{yoy, recta_medianas}}): n_rep; `verdad_total_inicial` y
  `verdad_subyacente_inicial` leídas de `unidad_comun/repeticiones_unidad_comun.csv`; media, mediana, desv_tipica (ddof=1);
  sesgo y RMSE respecto de la verdad total y de la subyacente; frac_mayor_3/5/7 (fracción de repeticiones con tasa > 3, 5, 7);
  y, por repetición, la diferencia (tasa - plr_C_rf_inicial) y (tasa - plr_L_inicial) de ese archivo: `dif_media_con_*`
  (con signo) y mediana, p95 y máximo del valor absoluto (`dif_abs_*`).
- `comprobaciones_sin_ruido.csv`: datos sin ruido (lineal_0 vale 1 y tasas 0 con tolerancia 1e-9, comprobado con aserción;
  lineal_1 es solo un dato).
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    args = ap.parse_args()
    salida = args.salida if args.salida.is_absolute() else ROOT / args.salida
    salida.mkdir(parents=True, exist_ok=True)

    chk = pd.DataFrame(comprobar_sin_ruido())
    chk.to_csv(salida / "comprobaciones_sin_ruido.csv", index=False, float_format=FMT)
    print(chk.to_string(index=False), flush=True)

    t0 = time.time()
    filas = []
    for emp in sim.EMPLAZAMIENTOS:
        k = sim.calibrar(emp).k
        for esc in sim.ESCENARIOS:
            for rep in range(args.reps):
                s = serie_normalizada(sim.simular(emp, esc, rep), k)
                y, r = tasas(s)
                filas.append({"emplazamiento": emp, "escenario": esc, "rep": rep, "n_dias_validos": int(s.notna().sum()),
                              "tasa_yoy": y, "tasa_recta_medianas": r})
            print(f"{emp} {esc}: {args.reps} reps ({time.time() - t0:.0f} s)", flush=True)
    rep = pd.DataFrame(filas)
    rep.to_csv(salida / "repeticiones_yoy.csv", index=False, float_format=FMT)
    uc = pd.read_csv(UC, float_precision="round_trip")
    res = resumir(rep, uc)
    res.to_csv(salida / "resumen_yoy.csv", index=False, float_format=FMT)
    (salida / "LEEME.md").write_text(LEEME.format(reps=args.reps, n=len(rep)), encoding="utf-8")
    print(f"repeticiones_yoy.csv: {len(rep)} filas; resumen_yoy.csv: {len(res)} filas; {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

