"""WP0-A: reproduce la especificación enviada y guarda sus series diarias.

Uso:
    .venv/Scripts/python.exe scripts/wp0_reproducir_enviada.py [--sistemas DS1 DS15 ...] [--salida CARPETA]
"""
from __future__ import annotations

import argparse
import json
import multiprocessing
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import base  # noqa: E402

RTOL, ATOL = 1e-9, 1e-12
COLS_ROB = ["theta", "se", "plr_pct", "var_d_tilde", "r2_nuisance_y", "r2_nuisance_d"]
COLS_EXTRA = ["year_min", "year_max", "year_span", "mean_energy"]

LEEME = """# Salidas de WP0-A: reproducción de la especificación enviada

Generado por `scripts/wp0_reproducir_enviada.py`. Para regenerar todo:

```
.venv/Scripts/python.exe scripts/wp0_reproducir_enviada.py
```

Subconjunto: `--sistemas DS1 DS15`; otra carpeta: `--salida RUTA`. No modifica `pipeline.py` ni `double_ml/`.
Los CSV llevan la precisión completa de pandas, fechas ISO y sin índice.

| Archivo | Contenido |
| --- | --- |
| `panel_diario/<DSxx>.csv` | Salida literal de `apply_qc_pipeline`: `date, energy_kwh, temp_mean, ghi_mean, rainfall, system, year, month`. |
| `predicciones/<DSxx>__<config>.csv` | `diagnostics_df` de `estimar_dml` (una fila por día modelado, en orden cronológico): `date, system, year, energy_kwh, ghi_mean, temp_mean, rainfall, D_normalized, Y_tilde, D_tilde, epsilon_hat, y_hat_oof, d_hat_oof` y `fold` (1 a 5, KFold sin barajar). Configuraciones: `A_RF_RF`, `B_Ridge_Ridge`, `C_RF_Ridge`. |
| `dml_results.csv` | Columnas de `double_ml/dml_results.csv` (`system, theta, se, t_stat, p_value, plr_pct, ci_95_plr_low, ci_95_plr_high, var_d_tilde, r2_nuisance_y, r2_nuisance_d, n_obs`) más `year_min, year_max, year_span, mean_energy`. Procede de la corrida `A_RF_RF`. |
| `robustness_results.csv` | Columnas de `double_ml/robustness_results.csv` (`config, learner_y, learner_d, theta, se, plr_pct, var_d_tilde, r2_nuisance_y, r2_nuisance_d, system`) más `t_stat, p_value, ci_95_plr_low, ci_95_plr_high, n_obs, year_min, year_max, year_span, mean_energy`. |
| `qc_audit.csv` | Auditoría de `apply_qc_pipeline`, mismas columnas que `double_ml/qc_audit.csv`. |
| `pliegues.csv` | Una fila por sistema, configuración y pliegue: `n_train, n_test, fecha_min_test, fecha_max_test, anios_test` (separados por `\\|`), `var_d_tilde`. |
| `verificacion_reproduccion.csv` | Una fila por sistema, archivo de referencia, configuración y columna: `referencia, reproducido, dif_abs, dif_rel, pasa`. Tolerancia `np.isclose(rtol=1e-9, atol=1e-12, equal_nan=True)`; `n_obs` y `qc_audit` por igualdad exacta. |

## Verificación

De 840 comparaciones pasan 838. Las dos que no pasan son el error estándar (`se`) de `B_Ridge_Ridge` en DS16 y DS17,
con diferencias relativas de 2,0e-8 y 5,9e-9; `theta`, la tasa y los demás diagnósticos de esas filas coinciden a 1e-13.
La tolerancia no se ha cambiado: se documenta la causa.

En los siete sistemas de Yulara, el día 2016-04-15 tiene una temperatura media de unos -72 millones de °C (código de
error del sensor). Con Ridge ese único día aporta el 99,99999 % de la suma de cuadrados de `D_tilde`, y su residuo final
es la diferencia de dos números del orden de 1e8 que coinciden en siete u ocho cifras. El error estándar pierde por
cancelación esas cifras y solo es estable hasta la octava: dos corridas en esta misma máquina ya difieren en ese orden.
Las cifras enviadas de Ridge en Yulara son, por tanto, un artefacto de ese día, que es lo que la especificación revisada corrige.

Al leer estos CSV conviene usar `float_precision="round_trip"` (los lectores de `soco_pv.revision.base` ya lo hacen):
el lector rápido de pandas puede desviarse en la última cifra, y en Yulara eso se amplifica.
"""


def comparar(sistema, archivo, config, columna, ref, rep, exacto):
    """Devuelve una fila de verificación."""
    try:
        ref_f, rep_f = float(ref), float(rep)
        numerico = True
    except (TypeError, ValueError):
        numerico = False
    if numerico:
        dif_abs = abs(rep_f - ref_f) if not (np.isnan(ref_f) and np.isnan(rep_f)) else 0.0
        denom = abs(ref_f)
        dif_rel = dif_abs / denom if denom > 0 else (0.0 if dif_abs == 0 else np.inf)
        if exacto:
            pasa = bool(rep_f == ref_f or (np.isnan(rep_f) and np.isnan(ref_f)))
        else:
            pasa = bool(np.isclose(rep_f, ref_f, rtol=RTOL, atol=ATOL, equal_nan=True))
    else:
        dif_abs = dif_rel = np.nan
        pasa = str(ref) == str(rep)
    return {
        "system": sistema, "archivo_referencia": archivo, "config": config, "columna": columna,
        "referencia": ref, "reproducido": rep, "dif_abs": dif_abs, "dif_rel": dif_rel, "pasa": pasa,
    }


def escribir_entorno(salida: Path) -> None:
    pip = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True).stdout
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    texto = (
        f"python: {sys.version}\nejecutable: {sys.executable}\nplataforma: {platform.platform()}\n"
        f"nucleos: {multiprocessing.cpu_count()}\ncommit_git: {commit}\n"
        f"fecha_corrida: {datetime.now().isoformat(timespec='seconds')}\n"
        f"orden: {' '.join(sys.argv)}\n\n--- pip freeze ---\n{pip}"
    )
    (salida / "entorno.txt").write_text(texto, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None, help="Subconjunto, p. ej. DS1 DS15")
    ap.add_argument("--salida", default=str(base.CARPETA_BASE), help="Carpeta de salida")
    args = ap.parse_args()

    sistemas = args.sistemas or list(pipeline.SYSTEMS.keys())
    for s in sistemas:
        if s not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {s}")
    salida = Path(args.salida)
    env = salida / "enviada"
    (env / "panel_diario").mkdir(parents=True, exist_ok=True)
    (env / "predicciones").mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    dml_rows, rob_rows, qc_rows, fold_rows = [], [], [], []
    for s in sistemas:
        ts = time.time()
        print(f"[{s}] cargando y aplicando QC...", flush=True)
        daily, audit = base.cargar_panel_enviado(s)
        daily.to_csv(env / "panel_diario" / f"{s}.csv", index=False)
        qc_rows.append({
            **audit,
            "filter_3_removed_years_json": json.dumps(audit["filter_3_removed_years"]),
            "final_valid_years_json": json.dumps(audit["final_valid_years"]),
        })
        for config, (ly, ld) in base.CONFIGURACIONES.items():
            res = base.ejecutar_configuracion(daily, config)
            res["diagnostics_df"].to_csv(env / "predicciones" / f"{s}__{config}.csv", index=False)
            fold_rows.append(base.resumen_pliegues(s, config, res))
            rob_rows.append({
                "config": config, "learner_y": ly, "learner_d": ld,
                **{c: res[c] for c in COLS_ROB},
                "system": s,
                **{c: res[c] for c in ["t_stat", "p_value", "ci_95_plr_low", "ci_95_plr_high", "n_obs"] + COLS_EXTRA},
            })
            if config == "A_RF_RF":
                dml_rows.append({
                    "system": s,
                    **{c: res[c] for c in ["theta", "se", "t_stat", "p_value", "plr_pct", "ci_95_plr_low",
                                           "ci_95_plr_high", "var_d_tilde", "r2_nuisance_y", "r2_nuisance_d", "n_obs"]},
                    **{c: res[c] for c in COLS_EXTRA},
                })
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)

    dml_df = pd.DataFrame(dml_rows)
    rob_df = pd.DataFrame(rob_rows)
    qc_df = pd.DataFrame(qc_rows)
    pd.concat(fold_rows, ignore_index=True).to_csv(env / "pliegues.csv", index=False)
    dml_df.to_csv(env / "dml_results.csv", index=False)
    rob_df.to_csv(env / "robustness_results.csv", index=False)
    qc_df.to_csv(env / "qc_audit.csv", index=False)

    # Verificación contra las cifras enviadas (se emparejan por system y config).
    filas = []
    ref_dml = pd.read_csv(ROOT / "double_ml" / "dml_results.csv").set_index("system")
    for s in sistemas:
        rep = dml_df.set_index("system").loc[s]
        for col in ref_dml.columns:
            filas.append(comparar(s, "dml_results.csv", "A_RF_RF", col, ref_dml.loc[s, col], rep[col], col == "n_obs"))
    ref_rob = pd.read_csv(ROOT / "double_ml" / "robustness_results.csv").set_index(["system", "config"])
    rep_rob = rob_df.set_index(["system", "config"])
    for s in sistemas:
        for config in base.CONFIGURACIONES:
            for col in COLS_ROB:
                filas.append(comparar(s, "robustness_results.csv", config, col,
                                      ref_rob.loc[(s, config), col], rep_rob.loc[(s, config), col], False))
    ref_qc = pd.read_csv(ROOT / "double_ml" / "qc_audit.csv", dtype=str).set_index("system")
    rep_qc = pd.read_csv(env / "qc_audit.csv", dtype=str).set_index("system")
    for s in sistemas:
        for col in ref_qc.columns:
            filas.append(comparar(s, "qc_audit.csv", "qc_audit", col, ref_qc.loc[s, col], rep_qc.loc[s, col], True))
    ver = pd.DataFrame(filas)
    ver.to_csv(env / "verificacion_reproduccion.csv", index=False)

    (env / "LEEME.md").write_text(LEEME, encoding="utf-8")
    escribir_entorno(salida)

    print("\n=== Resumen de la verificación ===")
    num = ver[ver["dif_rel"].notna()]
    for archivo, g in ver.groupby("archivo_referencia"):
        gn = g[g["dif_rel"].notna()]
        mx = gn["dif_rel"].max() if len(gn) else float("nan")
        print(f"{archivo}: comparaciones={len(g)} fallos={int((~g['pasa']).sum())} mayor_dif_rel={mx:.3e}")
    print(f"TOTAL: comparaciones={len(ver)} fallos={int((~ver['pasa']).sum())} "
          f"mayor_dif_rel={num['dif_rel'].max():.3e}")
    fallos = ver[~ver["pasa"]]
    if len(fallos):
        print("FALLOS:")
        print(fallos.to_string())
    print(f"Tiempo total: {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()

