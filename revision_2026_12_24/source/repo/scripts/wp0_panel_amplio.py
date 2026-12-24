"""WP0-B: panel diario amplio de todas las variables y manifiesto de los datos.

Uso:
    .venv/Scripts/python.exe scripts/wp0_panel_amplio.py [--sistemas DS1 DS15 ...] [--salida RUTA]
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline
from soco_pv.revision import panel_amplio as pa

SALIDA_DEFECTO = ROOT / "revision_igpl" / "resultados" / "wp0_base"
QC_AUDIT = ROOT / "double_ml" / "qc_audit.csv"

# (columna del pipeline enviado, columna del panel amplio)
COMPARACIONES = [
    ("ghi_mean", "Global_Horizontal_Radiation__media_pv"),
    ("temp_mean", "Weather_Temperature_Celsius__media_pv"),
    ("rainfall", "Weather_Daily_Rainfall__media_pv"),
]

LEEME = """# Panel diario amplio (WP0-B)

Generado por `scripts/wp0_panel_amplio.py`. Para regenerarlo desde la raiz del repositorio:

    .venv/Scripts/python.exe scripts/wp0_panel_amplio.py

(opciones: `--sistemas DS1 DS15 ...`, `--salida <carpeta>`; por defecto los 21 sistemas y
`revision_igpl/resultados/wp0_base`). Ultima ejecucion: sistemas {sistemas}.

## Archivos

- `<DSxx>.csv`: una fila por dia natural presente en el archivo (todos los anos, no solo 2011-2021).
- `verificacion_panel_amplio.csv`: comprobaciones contra la especificacion enviada
  (`double_ml/qc_audit.csv` y `pipeline.load_system_raw` + `pipeline.apply_qc_pipeline`),
  una fila por sistema y comprobacion, con elementos comparados, fallos, mayor diferencia absoluta y `pasa`.
- `extremos_variables.csv`: minimo y maximo absolutos de cada variable por sistema, con la fecha del dia en que
  aparecen (a partir de `V__min` y `V__max` de todas las filas). Solo descriptivo.
- `../manifiesto_datos.csv`: huella de cada CSV de cinco minutos (tamano, SHA-256, filas, rango temporal,
  intervalo mediano, columnas y columnas no numericas).

## Columnas del panel

- `system`, `date` (dia natural, ISO).
- `n_filas`: filas del archivo ese dia. `n_potencia_valida`: filas con `Active_Power` no ausente y `>= 0`
  (filtro 1 del pipeline). `n_potencia_nan`, `n_potencia_negativa`: filas con potencia ausente / negativa.
- Para cada variable numerica `V` (nombre original de la columna) y estadistico `E` en {{n, media, min, max, suma}}:
  - `V__E`: sobre todas las filas del dia.
  - `V__E_pv`: solo sobre las filas con potencia valida.
  - `n` cuenta valores no ausentes. `suma` es ausente si el dia no tiene ningun valor (no 0).
- Un dia sin filas con potencia valida aparece igualmente: `V__n_pv = 0` y el resto de columnas `_pv` ausentes.
- No se aplica ningun filtro de rango fisico ni umbral de cobertura.
- Los CSV se escriben con la precision completa de pandas.
"""


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def comparar(a, b) -> tuple[int, int, float]:
    """(n comparados, n fallos, mayor diferencia absoluta) con la tolerancia fijada."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    ok = np.isclose(a, b, rtol=1e-9, atol=1e-12, equal_nan=True)
    ambos = ~(np.isnan(a) | np.isnan(b))
    maxdif = float(np.abs(a[ambos] - b[ambos]).max()) if ambos.any() else 0.0
    if (np.isnan(a) != np.isnan(b)).any():
        maxdif = float("nan")
    return len(a), int((~ok).sum()), maxdif


def fila_verif(sistema, comprobacion, n, fallos, maxdif) -> dict:
    return {
        "system": sistema,
        "comprobacion": comprobacion,
        "n_comparados": n,
        "n_fallos": fallos,
        "max_dif_abs": maxdif,
        "pasa": fallos == 0,
    }


def verificar(sistema, meta, panel, filas_leidas, intervalo_h, auditoria) -> tuple[list[dict], list[str]]:
    filas: list[dict] = []
    ejemplos: list[str] = []
    aud = auditoria.loc[auditoria["system"] == sistema].iloc[0]
    esperado_filas = int(aud["raw_rows_initial"])
    esperado_validas = esperado_filas - int(aud["filter_1_removed_rows"])
    suma_validas = int(panel["n_potencia_valida"].sum())

    dif = abs(filas_leidas - esperado_filas)
    filas.append(fila_verif(sistema, "1a_filas_leidas_vs_qc_audit", 1, int(dif != 0), float(dif)))
    dif = abs(suma_validas - esperado_validas)
    filas.append(fila_verif(sistema, "1b_potencia_valida_vs_qc_audit", 1, int(dif != 0), float(dif)))

    enviado, _ = pipeline.apply_qc_pipeline(pipeline.load_system_raw(meta), sistema)
    enviado = enviado[["date", "energy_kwh", "ghi_mean", "temp_mean", "rainfall"]]
    fechas_panel = set(panel["date"])
    faltan = [d for d in enviado["date"] if d not in fechas_panel]
    filas.append(fila_verif(sistema, "3_dias_enviados_en_panel", len(enviado), len(faltan), float(len(faltan))))
    if faltan:
        ejemplos.append(f"{sistema} dias ausentes en el panel: {faltan[:5]}")

    union = enviado.merge(panel, on="date", how="inner", suffixes=("", "_amplio"))
    valores = [("energy_kwh", union["Active_Power__suma_pv"] * intervalo_h)]
    valores += [(c_env, union[c_amp]) for c_env, c_amp in COMPARACIONES]
    for nombre, nuevo in valores:
        n, fallos, maxdif = comparar(union[nombre], nuevo)
        filas.append(fila_verif(sistema, f"2_{nombre}", n, fallos, maxdif))
        if fallos:
            ok = np.isclose(union[nombre], nuevo, rtol=1e-9, atol=1e-12, equal_nan=True)
            malos = union.loc[~ok]
            for i in malos.index[:3]:
                ejemplos.append(f"{sistema} {nombre} {union.loc[i, 'date'].date()}: enviado={union.loc[i, nombre]!r} amplio={nuevo.loc[i]!r}")
    return filas, ejemplos


def extremos(sistema: str, panel: pd.DataFrame, numericas: list[str]) -> list[dict]:
    filas = []
    for v in numericas:
        mn, mx = panel[f"{v}__min"], panel[f"{v}__max"]
        if mn.notna().any():
            i, j = mn.idxmin(), mx.idxmax()
            filas.append({"system": sistema, "variable": v, "min_abs": mn[i], "fecha_min": panel.loc[i, "date"].date(),
                          "max_abs": mx[j], "fecha_max": panel.loc[j, "date"].date()})
        else:
            filas.append({"system": sistema, "variable": v, "min_abs": np.nan, "fecha_min": None,
                          "max_abs": np.nan, "fecha_max": None})
    return filas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    args = ap.parse_args()

    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    desconocidos = [s for s in sistemas if s not in pipeline.SYSTEMS]
    if desconocidos:
        raise SystemExit(f"Sistemas desconocidos: {desconocidos}")

    salida = args.salida
    carpeta = salida / "panel_diario_amplio"
    carpeta.mkdir(parents=True, exist_ok=True)
    auditoria = pd.read_csv(QC_AUDIT)

    manifiesto, verif, ext, ejemplos = [], [], [], []
    t0 = time.time()
    for s in sistemas:
        t1 = time.time()
        meta = pipeline.SYSTEMS[s]
        ruta = pipeline.DATA_DIR / meta.data_subdir / meta.file_name
        datos = pa.leer_csv_completo(ruta)
        numericas, no_num = pa.columnas_numericas(datos)
        intervalo_h = pa.intervalo_mediano_horas(datos)
        panel = pa.construir_panel_diario(datos, s)
        panel.to_csv(carpeta / f"{s}.csv", index=False)
        manifiesto.append({
            "system": s,
            "subcarpeta": meta.data_subdir,
            "ruta_relativa": ruta.relative_to(ROOT).as_posix(),
            "tamano_bytes": ruta.stat().st_size,
            "sha256": sha256_archivo(ruta),
            "filas_leidas": len(datos),
            "primera_marca": datos["timestamp"].min(),
            "ultima_marca": datos["timestamp"].max(),
            "intervalo_mediano_horas": intervalo_h,
            "n_dias": len(panel),
            "columnas": "|".join(datos.columns),
            "columnas_no_numericas": "|".join(no_num),
        })
        filas_leidas = len(datos)
        ext += extremos(s, panel, numericas)
        del datos
        gc.collect()
        f, e = verificar(s, meta, panel, filas_leidas, intervalo_h, auditoria)
        verif += f
        ejemplos += e
        print(f"{s}: {len(panel)} dias, {sum(not x['pasa'] for x in f)} comprobaciones fallidas, {time.time()-t1:.0f} s", flush=True)
        del panel
        gc.collect()

    pd.DataFrame(verif).to_csv(carpeta / "verificacion_panel_amplio.csv", index=False)
    pd.DataFrame(ext).to_csv(carpeta / "extremos_variables.csv", index=False)
    pd.DataFrame(manifiesto).to_csv(salida / "manifiesto_datos.csv", index=False)
    (carpeta / "LEEME.md").write_text(LEEME.format(sistemas=" ".join(sistemas)), encoding="utf-8")
    for e in ejemplos:
        print("FALLO:", e)
    print(f"Tiempo total: {time.time()-t0:.0f} s")


if __name__ == "__main__":
    main()

