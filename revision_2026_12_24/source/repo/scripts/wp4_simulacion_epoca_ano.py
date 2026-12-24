"""WP4: sensibilidad de época del año sobre las series simuladas (plan, «Parámetros fijados de antemano»).

Uso:
    .venv/Scripts/python.exe scripts/wp4_simulacion_epoca_ano.py [--emplazamientos alice yulara]
        [--escenarios lineal_0 ...] [--reps 200] [--salida CARPETA] [--solo-resumen]

Por repetición (mismas series y semillas que WP4: ``sim.simular(emp, esc, rep)``, con los armónicos añadidos):
- regresión lineal en las variantes base, estacional e interacción (``plr_L_{inicial,media}_<variante>``);
- DML RF/RF en la variante estacional (``plr_C_rf_{inicial,media}_estacional``, ``r2_energia_estacional``);
- contrafactual estacional (media diaria, años con >= 200 días) solo en ``lineal_0`` y ``lineal_1``
  (``cf_media_200_estacional``); vacío en los demás.
Comprobación obligatoria: ``plr_L_inicial_base`` coincide (rtol 1e-9) con ``plr_L_inicial`` de
``unidad_comun/repeticiones_unidad_comun.csv``; si no, el proceso se detiene.

Guarda ``repeticiones_ea__<emplazamiento>__<escenario>.csv`` por combinación (reanudable, una fila por repetición).
Se puede lanzar en varios procesos a la vez sobre combinaciones distintas. ``--solo-resumen`` escribe
``resumen_epoca_ano.csv``.
"""
from __future__ import annotations

import argparse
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
from soco_pv.revision import estacionalidad as est  # noqa: E402
from soco_pv.revision import simulacion as sim  # noqa: E402
from soco_pv.revision import unidad_comun  # noqa: E402

BASE = ROOT / "revision_igpl" / "resultados" / "wp4_simulacion"
SALIDA_DEFECTO = BASE / "epoca_ano"
UNIDAD_COMUN = BASE / "unidad_comun" / "repeticiones_unidad_comun.csv"
CARPETA_CF = BASE / "contrafactual"
UMBRALES = (3, 5, 7)
FRECUENCIA_AVANCE = 10
ESCENARIOS_CF = ("lineal_0", "lineal_1")
RTOL = 1e-9


def ruta_repeticiones(salida: Path, emp: str, esc: str) -> Path:
    return salida / f"repeticiones_ea__{emp}__{esc}.csv"


def repeticiones_hechas(ruta: Path) -> set[int]:
    if not ruta.exists():
        return set()
    return set(pd.read_csv(ruta, usecols=["rep"])["rep"].astype(int).tolist())


def cargar_referencia() -> pd.DataFrame:
    return pd.read_csv(UNIDAD_COMUN).set_index(["emplazamiento", "escenario", "rep"])


def fila_epoca(emp: str, esc: str, rep: int, ref: pd.DataFrame) -> dict:
    serie = est.anadir_armonicos(sim.simular(emp, esc, rep))
    fila = {"emplazamiento": emp, "escenario": esc, "rep": rep}
    for v in est.VARIANTES:
        t = est.tasa_regresion(serie, est.covariables(pipeline.FEATURES, v))
        fila[f"plr_L_inicial_{v}"] = t["plr_L_inicial"]
        fila[f"plr_L_media_{v}"] = t["plr_L_media"]
    esperado = float(ref.loc[(emp, esc, rep), "plr_L_inicial"])
    obtenido = fila["plr_L_inicial_base"]
    fila["dif_rel_L_base"] = abs(obtenido - esperado) / max(abs(esperado), 1.0)
    if not np.isclose(obtenido, esperado, rtol=RTOL, atol=0.0):
        sys.exit(f"[{emp}/{esc}/{rep}] plr_L_inicial_base {obtenido!r} no coincide con el guardado {esperado!r}")
    feats = est.covariables(pipeline.FEATURES, "estacional")
    r = pipeline.estimar_dml(serie, features=feats, learner_y="rf", learner_d="rf")
    t = unidad_comun.tasas(r["diagnostics_df"], feats)
    fila["plr_C_rf_inicial_estacional"] = t["plr_C_inicial"]
    fila["plr_C_rf_media_estacional"] = t["plr_C_media"]
    fila["r2_energia_estacional"] = float(r["r2_nuisance_y"])
    if esc in ESCENARIOS_CF:
        pred = cp.predicciones_cruzadas(serie, feats, min_dias=200, n_jobs=1)
        dias = cp.dias_por_anio(serie, feats)
        anos = sorted(a for a, n in dias.items() if n >= 200)
        fila["cf_media_200_estacional"] = cp.tasa_contrafactual(pred, anos, "media")["tasa"] if len(anos) >= 2 else np.nan
    else:
        fila["cf_media_200_estacional"] = np.nan
    return fila


def ejecutar_corrida(emplazamientos, escenarios, reps: int, salida: Path) -> None:
    ref = cargar_referencia()
    for emp in emplazamientos:
        for esc in escenarios:
            ruta = ruta_repeticiones(salida, emp, esc)
            hechas = repeticiones_hechas(ruta)
            pendientes = [r for r in range(reps) if r not in hechas]
            print(f"[{emp}/{esc}] {len(hechas)} ya guardadas, {len(pendientes)} pendientes", flush=True)
            t0 = time.time()
            for k, rep in enumerate(pendientes, start=1):
                fila = fila_epoca(emp, esc, rep, ref)
                pd.DataFrame([fila]).to_csv(ruta, mode="a", header=not ruta.exists(), index=False,
                                            float_format="%.17g")
                if k % FRECUENCIA_AVANCE == 0 or k == len(pendientes):
                    print(f"[{emp}/{esc}] {k}/{len(pendientes)} repeticiones, {time.time() - t0:.1f} s", flush=True)


def _estadisticos(x: np.ndarray, vt: float, vs: float) -> dict:
    ok = ~np.isnan(x)
    xv = x[ok]
    n = len(xv)
    out = {
        "n_rep": int(n),
        "media": float(xv.mean()) if n else np.nan,
        "desv_tipica": float(xv.std(ddof=1)) if n > 1 else np.nan,
        "sesgo_total": float(xv.mean() - vt) if n else np.nan,
        "rmse_total": float(np.sqrt(np.mean((xv - vt) ** 2))) if n else np.nan,
        "sesgo_subyacente": float(xv.mean() - vs) if n else np.nan,
    }
    for u in UMBRALES:
        out[f"frac_mayor_{u}"] = float(np.mean(xv > u)) if n else np.nan
    return out


def resumen_epoca(salida: Path) -> pd.DataFrame:
    archivos = sorted(salida.glob("repeticiones_ea__*__*.csv"))
    if not archivos:
        raise FileNotFoundError(f"No hay repeticiones_ea__*.csv en {salida}")
    ea = pd.concat([pd.read_csv(a) for a in archivos], ignore_index=True)
    uc = pd.read_csv(UNIDAD_COMUN)
    filas = []
    for (emp, esc), g in ea.groupby(["emplazamiento", "escenario"], sort=False):
        u = uc[(uc["emplazamiento"] == emp) & (uc["escenario"] == esc)]
        m = g.merge(u[["rep", "plr_C_rf_inicial", "verdad_total_inicial", "verdad_subyacente_inicial"]], on="rep")
        vt = float(u["verdad_total_inicial"].iloc[0])
        vs = float(u["verdad_subyacente_inicial"].iloc[0])
        ruta_cf = CARPETA_CF / f"repeticiones_cf__{emp}__{esc}.csv"
        if ruta_cf.exists():
            m = m.merge(pd.read_csv(ruta_cf)[["rep", "cf_media_200"]], on="rep", how="left")
        else:
            m["cf_media_200"] = np.nan
        # (estimador, columna, base de la diferencia pareada)
        estimadores = [
            ("L_base", "plr_L_inicial_base", None),
            ("L_estacional", "plr_L_inicial_estacional", "plr_L_inicial_base"),
            ("L_interaccion", "plr_L_inicial_interaccion", "plr_L_inicial_base"),
            ("C_rf_base", "plr_C_rf_inicial", None),
            ("C_rf_estacional", "plr_C_rf_inicial_estacional", "plr_C_rf_inicial"),
        ]
        if m["cf_media_200_estacional"].notna().any():
            estimadores += [("cf_media_200_base", "cf_media_200", None),
                            ("cf_media_200_estacional", "cf_media_200_estacional", "cf_media_200")]
        for nombre, col, base in estimadores:
            x = m[col].to_numpy(dtype=float)
            fila = {"emplazamiento": emp, "escenario": esc, "estimador": nombre,
                    "verdad_total_inicial": vt, "verdad_subyacente_inicial": vs}
            fila.update(_estadisticos(x, vt, vs))
            if base is not None:
                dif = (m[col] - m[base]).dropna().to_numpy(dtype=float)
                fila["dif_media"] = float(dif.mean()) if len(dif) else np.nan
                fila["dif_p2_5"] = float(np.percentile(dif, 2.5)) if len(dif) else np.nan
                fila["dif_p97_5"] = float(np.percentile(dif, 97.5)) if len(dif) else np.nan
            else:
                fila["dif_media"] = fila["dif_p2_5"] = fila["dif_p97_5"] = np.nan
            filas.append(fila)
    res = pd.DataFrame(filas)
    res.to_csv(salida / "resumen_epoca_ano.csv", index=False, float_format="%.17g")
    print(f"resumen_epoca_ano.csv escrito en {salida} ({len(res)} filas, {len(ea)} repeticiones); "
          f"diferencia relativa máxima de la comprobación L base: {ea['dif_rel_L_base'].max():.3e}", flush=True)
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
    if a.solo_resumen:
        resumen_epoca(a.salida)
    else:
        ejecutar_corrida(a.emplazamientos, a.escenarios, a.reps, a.salida)


if __name__ == "__main__":
    main()

