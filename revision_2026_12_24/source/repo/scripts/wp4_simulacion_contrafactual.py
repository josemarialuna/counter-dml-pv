"""WP4: contrafactual del congreso aplicado a las series simuladas, con la pérdida verdadera en la unidad común.

Uso:
    .venv/Scripts/python.exe scripts/wp4_simulacion_contrafactual.py [--emplazamientos alice yulara]
        [--escenarios lineal_0 ...] [--reps 200] [--salida CARPETA] [--solo-resumen]

Por repetición (mismas series y semillas que WP4: ``sim.simular(emp, esc, rep)``) calcula tres variantes:
``cf_suma_300`` (años con >= 300 días, energía anual = suma, algoritmo del congreso), ``cf_media_300`` (años con >= 300
días, media diaria) y ``cf_media_200`` (años con >= 200 días, media diaria). Las predicciones cruzadas se calculan una
vez con ``min_dias=200`` y de ahí salen las tres tasas. Si un conjunto tiene menos de dos años, la tasa queda vacía y
se anota en ``motivo``.

Guarda un ``repeticiones_cf__<emplazamiento>__<escenario>.csv`` por combinación (reanudable: añade una fila por
repetición y omite las ya guardadas). Se puede lanzar en varios procesos a la vez sobre combinaciones distintas; cada
proceso escribe solo sus archivos. ``resumen_contrafactual.csv`` se calcula con ``--solo-resumen`` (o al terminar una
corrida sin ``--solo-resumen`` solo si se piden todas las combinaciones).

Pérdida verdadera en la unidad común (nivel inicial), por conjunto de años y calculada con la serie sin ruido:
``y = L*g``; ``D = (year - min)/(max - min)`` dentro del conjunto; ``pend`` = pendiente de MCO de ``y`` sobre ``D``;
``verdad = -(pend/span)/(mean(y) - pend*mean(D))*100``. La subyacente usa ``y = 1 - R_SUBYACENTE[esc]*tau``.
Comprobación: con todos los años del panel coincide (rtol 1e-9, atol 1e-10 %/año porque varias pérdidas verdaderas son
cero) con la conversión de ``sim.verdad``; la diferencia que se imprime es relativa a max(|valor|, 1).

Si existe ``unidad_comun/repeticiones_unidad_comun.csv``, el resumen añade la diferencia pareada por repetición con
``plr_C_rf_inicial`` y ``plr_L_inicial``.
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

warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import contrafactual_panel as cp  # noqa: E402
from soco_pv.revision import simulacion as sim  # noqa: E402
from soco_pv.revision import simulacion_estimadores as se  # noqa: E402

BASE = ROOT / "revision_igpl" / "resultados" / "wp4_simulacion"
SALIDA_DEFECTO = BASE / "contrafactual"
UNIDAD_COMUN = BASE / "unidad_comun" / "repeticiones_unidad_comun.csv"
UMBRALES = (3, 5, 7)
FRECUENCIA_AVANCE = 10
# variante -> (mínimo de días por año, agregación)
VARIANTES = {"cf_suma_300": (300, "suma"), "cf_media_300": (300, "media"), "cf_media_200": (200, "media")}


def ruta_repeticiones(salida: Path, emp: str, esc: str) -> Path:
    return salida / f"repeticiones_cf__{emp}__{esc}.csv"


def repeticiones_hechas(ruta: Path) -> set[int]:
    if not ruta.exists():
        return set()
    return set(pd.read_csv(ruta, usecols=["rep"])["rep"].astype(int).tolist())


def fila_contrafactual(emp: str, esc: str, rep: int) -> dict:
    serie = sim.simular(emp, esc, rep)
    dias = cp.dias_por_anio(serie)
    anos = {300: sorted(a for a, n in dias.items() if n >= 300), 200: sorted(a for a, n in dias.items() if n >= 200)}
    pred = cp.predicciones_cruzadas(serie, min_dias=200, n_jobs=1)
    fila = {"emplazamiento": emp, "escenario": esc, "rep": rep, "n_obs": int(sum(dias.values())),
            "anos_300": json.dumps(anos[300]), "anos_200": json.dumps(anos[200])}
    motivos = []
    for nombre, (minimo, agg) in VARIANTES.items():
        if len(anos[minimo]) < 2:
            fila[nombre] = np.nan
            motivos.append(f"{nombre}: menos de dos años con >= {minimo} días")
        else:
            fila[nombre] = cp.tasa_contrafactual(pred, anos[minimo], agg)["tasa"]
    fila["motivo"] = "; ".join(motivos)
    return fila


def ejecutar_corrida(emplazamientos, escenarios, reps: int, salida: Path) -> None:
    for emp in emplazamientos:
        for esc in escenarios:
            ruta = ruta_repeticiones(salida, emp, esc)
            hechas = repeticiones_hechas(ruta)
            pendientes = [r for r in range(reps) if r not in hechas]
            print(f"[{emp}/{esc}] {len(hechas)} ya guardadas, {len(pendientes)} pendientes", flush=True)
            t0 = time.time()
            for k, rep in enumerate(pendientes, start=1):
                fila = fila_contrafactual(emp, esc, rep)
                pd.DataFrame([fila]).to_csv(ruta, mode="a", header=not ruta.exists(), index=False,
                                            float_format="%.17g")
                if k % FRECUENCIA_AVANCE == 0 or k == len(pendientes):
                    print(f"[{emp}/{esc}] {k}/{len(pendientes)} repeticiones, {time.time() - t0:.1f} s", flush=True)


def _pendiente(y: np.ndarray, d: np.ndarray) -> float:
    dc = d - d.mean()
    return float(np.dot(dc, y - y.mean()) / np.dot(dc, dc))


def verdades_conjunto(emp: str, esc: str) -> dict:
    """Pérdidas verdaderas en la unidad común por conjunto de años (300, 200 y todos los del panel)."""
    serie = sim.simular(emp, esc, 0, ruido=False)
    datos = serie.dropna(subset=list(pipeline.FEATURES) + ["energy_kwh", "year"])
    dias = cp.dias_por_anio(serie)
    conjuntos = {"300": sorted(a for a, n in dias.items() if n >= 300),
                 "200": sorted(a for a, n in dias.items() if n >= 200), "panel": sorted(dias)}
    out = {}
    for nombre, anos in conjuntos.items():
        if len(anos) < 2:
            out[nombre] = {"anos": anos, "verdad_total_inicial": np.nan, "verdad_subyacente_inicial": np.nan}
            continue
        g = datos[datos["year"].isin(anos)]
        year = g["year"].to_numpy(dtype=float)
        span = float(year.max() - year.min())
        d = (year - year.min()) / span
        res = {"anos": anos}
        for clave, y in (("verdad_total_inicial", g["L"].to_numpy() * g["g"].to_numpy()),
                         ("verdad_subyacente_inicial", 1.0 - sim.R_SUBYACENTE[esc] * g["tau"].to_numpy())):
            pend = _pendiente(np.asarray(y, dtype=float), d)
            res[clave] = float(-(pend / span) / (float(np.mean(y)) - pend * float(d.mean())) * 100.0) + 0.0
        out[nombre] = res
    return out


def comprobar_verdad(emp: str, esc: str, v: dict) -> float:
    """Diferencia relativa máxima entre la verdad del conjunto «panel» y la conversión de ``sim.verdad``."""
    p = se.preparar(sim.simular(emp, esc, 0, ruido=False))
    anos, dbar = p["year_span"], float(p["d"].mean())
    ref = sim.verdad(emp, esc)
    dif = 0.0
    for clave_ref, clave in (("verdad_total", "verdad_total_inicial"), ("verdad_subyacente", "verdad_subyacente_inicial")):
        r = ref[clave_ref]
        r_ini = r / (1.0 + r * anos * dbar / 100.0)
        x = v["panel"][clave]
        if not np.isclose(x, r_ini, rtol=1e-9, atol=1e-10):
            sys.exit(f"[{emp}/{esc}] {clave}: {x!r} no coincide con la conversión de sim.verdad ({r_ini!r})")
        dif = max(dif, abs(x - r_ini) / max(abs(r_ini), 1.0))
    return dif


def formato_anos(anos: list[int]) -> str:
    return f"{min(anos)}-{max(anos)} ({len(anos)})" if anos else "ninguno (0)"


def resumen_contrafactual(salida: Path) -> pd.DataFrame:
    archivos = sorted(salida.glob("repeticiones_cf__*__*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No hay repeticiones_cf__*.csv en {salida}")
    df = pd.concat([pd.read_csv(a) for a in archivos], ignore_index=True)
    uc = pd.read_csv(UNIDAD_COMUN) if UNIDAD_COMUN.exists() else None
    filas, dmax = [], 0.0
    for (emp, esc), g in df.groupby(["emplazamiento", "escenario"], sort=False):
        v = verdades_conjunto(emp, esc)
        dmax = max(dmax, comprobar_verdad(emp, esc, v))
        for nombre, (minimo, _) in VARIANTES.items():
            conj = v[str(minimo)]
            otros = int((g[f"anos_{minimo}"] != json.dumps(conj["anos"])).sum())
            x = g[nombre].to_numpy(dtype=float)
            ok = ~np.isnan(x)
            xv = x[ok]
            vt, vs = conj["verdad_total_inicial"], conj["verdad_subyacente_inicial"]
            fila = {
                "emplazamiento": emp, "escenario": esc, "variante": nombre, "n_rep": int(ok.sum()),
                "anos": formato_anos(conj["anos"]), "mismos_anos_que_panel": conj["anos"] == v["panel"]["anos"],
                "reps_con_otros_anos": otros,
                "verdad_total_inicial": vt, "verdad_subyacente_inicial": vs,
                "media": float(xv.mean()) if len(xv) else np.nan,
                "desv_tipica": float(xv.std(ddof=1)) if len(xv) > 1 else np.nan,
                "sesgo_total": float(xv.mean() - vt) if len(xv) else np.nan,
                "rmse_total": float(np.sqrt(np.mean((xv - vt) ** 2))) if len(xv) else np.nan,
                "sesgo_subyacente": float(xv.mean() - vs) if len(xv) else np.nan,
                "rmse_subyacente": float(np.sqrt(np.mean((xv - vs) ** 2))) if len(xv) else np.nan,
            }
            for u in UMBRALES:
                fila[f"frac_mayor_{u}"] = float(np.mean(xv > u)) if len(xv) else np.nan
            if uc is not None:
                for ref, etq in (("plr_C_rf_inicial", "C_rf"), ("plr_L_inicial", "L")):
                    m = g[["rep", nombre]].merge(
                        uc[(uc["emplazamiento"] == emp) & (uc["escenario"] == esc)][["rep", ref]], on="rep").dropna()
                    dif = m[nombre].to_numpy(dtype=float) - m[ref].to_numpy(dtype=float)
                    fila[f"dif_media_con_{etq}"] = float(dif.mean()) if len(dif) else np.nan
                    fila[f"dif_abs_max_con_{etq}"] = float(np.abs(dif).max()) if len(dif) else np.nan
            filas.append(fila)
    print(f"Comprobación de la pérdida verdadera (conjunto panel vs sim.verdad): diferencia relativa máxima {dmax:.3e}",
          flush=True)
    res = pd.DataFrame(filas)
    res.to_csv(salida / "resumen_contrafactual.csv", index=False, float_format="%.17g")
    print(f"resumen_contrafactual.csv escrito en {salida} ({len(res)} filas, {len(df)} repeticiones)", flush=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emplazamientos", nargs="+", default=list(sim.EMPLAZAMIENTOS), choices=list(sim.EMPLAZAMIENTOS))
    ap.add_argument("--escenarios", nargs="+", default=list(sim.ESCENARIOS), choices=list(sim.ESCENARIOS))
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    ap.add_argument("--solo-resumen", action="store_true")
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    if not a.solo_resumen:
        ejecutar_corrida(a.emplazamientos, a.escenarios, a.reps, a.salida)
        if set(a.emplazamientos) == set(sim.EMPLAZAMIENTOS) and set(a.escenarios) == set(sim.ESCENARIOS):
            resumen_contrafactual(a.salida)
        return
    resumen_contrafactual(a.salida)


if __name__ == "__main__":
    main()

