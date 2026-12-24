"""WP4-B: estimadores e intervalos sobre las series simuladas, y comprobación por inyección en paneles reales.

Uso:
    .venv/Scripts/python.exe scripts/wp4_simulacion.py [--emplazamientos alice yulara] [--escenarios lineal_0 ...]
        [--reps 200] [--salida CARPETA] [--solo-resumen] [--inyeccion]

Guarda ``repeticiones__<emplazamiento>__<escenario>.csv`` (reanudable: omite las repeticiones ya guardadas) y, al final,
``resumen_estimadores.csv`` y ``resumen_intervalos.csv`` (calculados con todos los ``repeticiones__*.csv`` de la carpeta).
Con ``--inyeccion`` (sin repeticiones) escribe ``inyeccion.csv``. No lee los datos de cinco minutos ni modifica ``pipeline.py``.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import warnings

# Aviso repetido de scikit-learn con n_jobs=-1 (no afecta a los resultados).
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.revision import especificacion as esp, simulacion as sim  # noqa: E402
from soco_pv.revision import simulacion_estimadores as se  # noqa: E402

SALIDA_DEFECTO = ROOT / "revision_igpl" / "resultados" / "wp4_simulacion" / "corridas"
SISTEMAS_INYECCION = ("DS1", "DS2", "DS3", "DS4")
R_INYECCION = (0.005, 0.01)
UMBRALES = (5, 3, 7)
FRECUENCIA_AVANCE = 10


def ruta_repeticiones(salida: Path, emplazamiento: str, escenario: str) -> Path:
    return salida / f"repeticiones__{emplazamiento}__{escenario}.csv"


def repeticiones_hechas(ruta: Path) -> set[int]:
    if not ruta.exists():
        return set()
    return set(pd.read_csv(ruta, usecols=["rep"])["rep"].astype(int).tolist())


def ejecutar_corrida(emplazamientos, escenarios, reps: int, salida: Path) -> None:
    for emp in emplazamientos:
        for esc in escenarios:
            ruta = ruta_repeticiones(salida, emp, esc)
            hechas = repeticiones_hechas(ruta)
            pendientes = [r for r in range(reps) if r not in hechas]
            print(f"[{emp}/{esc}] {len(hechas)} ya guardadas, {len(pendientes)} pendientes", flush=True)
            if not pendientes:
                continue
            v = sim.verdad(emp, esc)
            t0 = time.time()
            for k, rep in enumerate(pendientes, start=1):
                serie = sim.simular(emp, esc, rep)
                fila = {"emplazamiento": emp, "escenario": esc, "rep": rep, **se.fila_repeticion(serie)}
                fila = {"emplazamiento": emp, "escenario": esc, "rep": rep, "n_obs": fila.pop("n_obs"),
                        "verdad_total": v["verdad_total"], "verdad_subyacente": v["verdad_subyacente"],
                        **{k2: v2 for k2, v2 in fila.items() if k2 not in ("emplazamiento", "escenario", "rep")}}
                pd.DataFrame([fila]).to_csv(ruta, mode="a", header=not ruta.exists(), index=False)
                if k % FRECUENCIA_AVANCE == 0 or k == len(pendientes):
                    print(f"[{emp}/{esc}] {k}/{len(pendientes)} repeticiones, {time.time() - t0:.1f} s", flush=True)


def cargar_repeticiones(salida: Path) -> pd.DataFrame:
    archivos = sorted(salida.glob("repeticiones__*__*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No hay repeticiones__*.csv en {salida}")
    return pd.concat([pd.read_csv(a) for a in archivos], ignore_index=True)


def resumen_estimadores(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for (emp, esc), g in df.groupby(["emplazamiento", "escenario"], sort=False):
        vt, vs = float(g["verdad_total"].iloc[0]), float(g["verdad_subyacente"].iloc[0])
        for e in se.ESTIMADORES:
            x = g[f"plr_{e}"].to_numpy(dtype=float)
            fila = {
                "emplazamiento": emp, "escenario": esc, "estimador": e, "n_rep": int(len(x)),
                "verdad_total": vt, "verdad_subyacente": vs,
                "media": float(x.mean()), "desv_tipica": float(x.std(ddof=1)) if len(x) > 1 else np.nan,
                "sesgo_total": float(x.mean() - vt), "rmse_total": float(np.sqrt(np.mean((x - vt) ** 2))),
                "sesgo_subyacente": float(x.mean() - vs), "rmse_subyacente": float(np.sqrt(np.mean((x - vs) ** 2))),
            }
            for u in UMBRALES:
                fila[f"frac_mayor_{u}"] = float(np.mean(x > u))
            filas.append(fila)
    return pd.DataFrame(filas)


def resumen_intervalos(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for (emp, esc), g in df.groupby(["emplazamiento", "escenario"], sort=False):
        vt, vs = g["verdad_total"].to_numpy(), g["verdad_subyacente"].to_numpy()
        for cfg in se.CONFIGURACIONES:
            nombres = list(se.INTERVALOS) + (["jackknife"] if cfg == "ridge" else [])
            for nom in nombres:
                lo, hi = g[f"ic_{nom}_{cfg}_inf"].to_numpy(dtype=float), g[f"ic_{nom}_{cfg}_sup"].to_numpy(dtype=float)
                filas.append({
                    "emplazamiento": emp, "escenario": esc, "configuracion": cfg, "intervalo": nom,
                    "n_rep": int(len(g)),
                    "cobertura_total": float(np.mean((lo <= vt) & (vt <= hi))),
                    "cobertura_subyacente": float(np.mean((lo <= vs) & (vs <= hi))),
                    "frac_excluye_cero": float(np.mean((lo > 0) | (hi < 0))),
                    "anchura_media": float(np.mean(hi - lo)),
                })
    return pd.DataFrame(filas)


def escribir_resumenes(salida: Path) -> None:
    df = cargar_repeticiones(salida)
    resumen_estimadores(df).to_csv(salida / "resumen_estimadores.csv", index=False)
    resumen_intervalos(df).to_csv(salida / "resumen_intervalos.csv", index=False)
    print(f"Resumenes escritos en {salida} ({len(df)} repeticiones)", flush=True)


def ejecutar_inyeccion(salida: Path) -> None:
    filas = []
    for sid in SISTEMAS_INYECCION:
        panel = esp.leer_panel(sid, "revisada")
        original = se.tasas_estimadores(panel)
        print(f"[inyeccion/{sid}] original: " + ", ".join(f"{k}={v:.4f}" for k, v in original.items()), flush=True)
        for r in R_INYECCION:
            inyectado = se.tasas_estimadores(sim.inyectar(panel, r))
            for e in se.ESTIMADORES:
                p0, p1 = original[e], inyectado[e]
                filas.append({
                    "sistema": sid, "r": r, "estimador": e, "tasa_original": p0, "tasa_inyectada": p1,
                    "cambio": p1 - p0, "cambio_esperado_aprox": se.cambio_esperado(panel, p0, r),
                })
    pd.DataFrame(filas).to_csv(salida / "inyeccion.csv", index=False)
    print(f"inyeccion.csv escrito en {salida} ({len(filas)} filas)", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--emplazamientos", nargs="+", default=list(sim.EMPLAZAMIENTOS), choices=list(sim.EMPLAZAMIENTOS))
    ap.add_argument("--escenarios", nargs="+", default=list(sim.ESCENARIOS), choices=list(sim.ESCENARIOS))
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    ap.add_argument("--solo-resumen", action="store_true")
    ap.add_argument("--inyeccion", action="store_true")
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    if a.inyeccion:
        ejecutar_inyeccion(a.salida)
        return
    if not a.solo_resumen:
        ejecutar_corrida(a.emplazamientos, a.escenarios, a.reps, a.salida)
    escribir_resumenes(a.salida)


if __name__ == "__main__":
    main()

