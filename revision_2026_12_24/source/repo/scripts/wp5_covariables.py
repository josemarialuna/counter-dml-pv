"""WP5-B: covariables adicionales, conjuntos de covariables y perfil de mediodía.

Uso:
    .venv/Scripts/python.exe scripts/wp5_covariables.py [--sistemas DS1 DS15 ...] [--salida CARPETA]
                                                        [--solo-ajustes] [--sin-ajustes]

Lee cada CSV de cinco minutos (un sistema cada vez). Con ``--solo-ajustes`` no relee los datos de cinco
minutos: usa ``covariables_diarias/<DS>.csv`` ya guardadas y rehace solo los ajustes DML (Parte 2).
Con ``--sin-ajustes`` hace solo las Partes 1 y 3. Los resultados por sistema se guardan en
``<salida>/parciales/`` y las tablas conjuntas se reconstruyen con todos los sistemas que haya allí.
No modifica ``pipeline.py``.
"""
from __future__ import annotations

import argparse
import gc
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import covariables as cov  # noqa: E402

SALIDA_DEFECTO = ROOT / "revision_igpl" / "resultados" / "wp5_covariables"
TODOS = sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
YULARA = [s for s in TODOS if not cov.es_alice(s)]


def guardar(df: pd.DataFrame, ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta, index=False, float_format=None)


def leer(ruta: Path, fechas: list[str] | None = None) -> pd.DataFrame:
    return pd.read_csv(ruta, parse_dates=fechas or [], float_precision="round_trip")


def procesar_datos(sid: str, salida: Path) -> None:
    t0 = time.time()
    datos = cov.leer_cinco_minutos(sid)
    p995 = cov.p995_del_sistema(sid)
    diarias = cov.covariables_diarias(datos, sid, p995)
    guardar(diarias, salida / "covariables_diarias" / f"{sid}.csv")
    parc = salida / "parciales"
    guardar(pd.DataFrame([cov.comparar_con_panel(diarias, sid)]), parc / f"{sid}__coherencia.csv")
    guardar(cov.cobertura_anual(diarias, sid), parc / f"{sid}__cobertura.csv")
    guardar(pd.DataFrame([cov.hora_maxima_ghi(datos, sid)]), parc / f"{sid}__hora_max.csv")
    guardar(cov.perfil_mediodia_mensual(datos, sid, p995), parc / f"{sid}__mediodia.csv")
    if sid in YULARA:
        guardar(cov.perfil_horario_yulara(datos, sid, p995), parc / f"{sid}__horario.csv")
    del datos
    gc.collect()
    print(f"[{sid}] datos de cinco minutos procesados en {time.time() - t0:.0f} s", flush=True)


def procesar_ajustes(sid: str, salida: Path, conjuntos: list[str] | None = None) -> None:
    t0 = time.time()
    diarias = leer(salida / "covariables_diarias" / f"{sid}.csv", ["date"])
    parc = salida / "parciales"
    nuevos = cov.ajustes_sistema(sid, diarias, conjuntos)
    if conjuntos is not None and (parc / f"{sid}__ajustes.csv").exists():
        previos = leer(parc / f"{sid}__ajustes.csv")
        nuevos = pd.concat([previos[~previos["conjunto"].isin(conjuntos)], nuevos], ignore_index=True)
    guardar(nuevos, parc / f"{sid}__ajustes.csv")
    guardar(pd.DataFrame([cov.verificar_base_ridge(sid)]), parc / f"{sid}__verif_base.csv")
    print(f"[{sid}] ajustes en {time.time() - t0:.0f} s", flush=True)


def consolidar(salida: Path) -> None:
    parc = salida / "parciales"

    def unir(sufijo: str, nombre: str) -> None:
        ficheros = [parc / f"{s}__{sufijo}.csv" for s in TODOS if (parc / f"{s}__{sufijo}.csv").exists()]
        if ficheros:
            guardar(pd.concat([leer(f) for f in ficheros], ignore_index=True), salida / nombre)

    unir("coherencia", "verificacion_coherencia_panel.csv")
    unir("cobertura", "cobertura_covariables_anual.csv")
    unir("hora_max", "hora_maxima_ghi.csv")
    unir("mediodia", "perfil_mediodia_mensual.csv")
    unir("horario", "perfil_horario_yulara.csv")
    unir("ajustes", "conjuntos_covariables.csv")
    unir("verif_base", "verificacion_base_ridge.csv")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sistemas", nargs="+", default=TODOS)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    ap.add_argument("--solo-ajustes", action="store_true", help="no relee los datos de cinco minutos")
    ap.add_argument("--sin-ajustes", action="store_true", help="no rehace los ajustes DML")
    ap.add_argument("--conjuntos", nargs="+", default=None, help="rehace solo estos conjuntos y conserva el resto")
    a = ap.parse_args()
    print(f"scripts/wp5_covariables.py sistemas={a.sistemas} salida={a.salida} "
          f"solo_ajustes={a.solo_ajustes} sin_ajustes={a.sin_ajustes}", flush=True)
    for sid in a.sistemas:
        if sid not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {sid}")
        if not a.solo_ajustes:
            procesar_datos(sid, a.salida)
        if not a.sin_ajustes:
            procesar_ajustes(sid, a.salida, a.conjuntos)
    consolidar(a.salida)
    print("Tablas conjuntas actualizadas.", flush=True)


if __name__ == "__main__":
    main()

