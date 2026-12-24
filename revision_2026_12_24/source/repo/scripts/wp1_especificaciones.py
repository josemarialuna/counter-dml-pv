"""WP1-A (parte 2): ajustes DML de las especificaciones (enviada, filtrada, revisada y variantes), reconciliación, sensibilidad y tablas conjuntas.

Uso (después de ``scripts/wp1_auditoria_datos.py``, con la misma ``--salida``):
    .venv/Scripts/python.exe scripts/wp1_especificaciones.py [--sistemas DS1 DS15 ...] [--salida CARPETA]

Usa ``pipeline.estimar_dml`` a través de ``base.ejecutar_configuracion``. No modifica ``pipeline.py`` ni WP0.
"""
from __future__ import annotations

import argparse
import gc
import itertools
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import base, especificacion as esp  # noqa: E402

COLS_RES = [
    "theta", "se", "t_stat", "p_value", "plr_pct", "ci_95_plr_low", "ci_95_plr_high", "var_d_tilde",
    "r2_nuisance_y", "r2_nuisance_d", "n_obs", "year_min", "year_max", "year_span", "mean_energy",
]
VARS_METEO = {
    "ghi": "Global_Horizontal_Radiation",
    "temperatura": "Weather_Temperature_Celsius",
    "lluvia": "Weather_Daily_Rainfall",
}


def ajustar(panel: pd.DataFrame, config: str):
    """Devuelve (resultado o None, texto de error)."""
    try:
        return base.ejecutar_configuracion(panel, config), ""
    except Exception as e:  # el error se registra y lo revisa la sesión principal
        return None, f"{type(e).__name__}: {e}"


def fila_resultado(system_id, especificacion, config, res, error=""):
    fila = {"system": system_id, "especificacion": especificacion, "config": config}
    for c in COLS_RES:
        fila[c] = res[c] if res is not None else np.nan
    fila["error"] = error
    return fila


def grupos_meteorologia(sistemas: list[str]) -> pd.DataFrame:
    """Para cada par de sistemas de la misma subcarpeta: días comunes y fracción de medias diarias idénticas."""
    carpeta = base.CARPETA_BASE / "panel_diario_amplio"
    filas = []
    por_sub: dict[str, list[str]] = {}
    for s in sistemas:
        por_sub.setdefault(pipeline.SYSTEMS[s].data_subdir, []).append(s)
    for sub, lista in por_sub.items():
        cols = ["date"] + [f"{v}__media" for v in VARS_METEO.values()]
        paneles = {
            s: pd.read_csv(carpeta / f"{s}.csv", usecols=cols, parse_dates=["date"], float_precision="round_trip").set_index("date")
            for s in lista
        }
        for a, b in itertools.combinations(lista, 2):
            for nombre, v in VARS_METEO.items():
                col = f"{v}__media"
                x, y = paneles[a][col], paneles[b][col]
                comunes = x.index.intersection(y.index)
                xa, ya = x.loc[comunes], y.loc[comunes]
                ambos = xa.notna() & ya.notna()
                n = int(ambos.sum())
                iguales = int((xa[ambos] == ya[ambos]).sum())
                filas.append(
                    {
                        "subcarpeta": sub, "sistema_a": a, "sistema_b": b, "variable": v,
                        "n_dias_comunes": n, "n_dias_identicos": iguales,
                        "fraccion_identica": iguales / n if n else np.nan,
                        "max_dif_abs": float((xa[ambos] - ya[ambos]).abs().max()) if n else np.nan,
                    }
                )
    return pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", default=str(esp.CARPETA_WP1))
    args = ap.parse_args()

    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    for s in sistemas:
        if s not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {s}")
    salida = Path(args.salida)
    for e in ("filtrada", "revisada"):
        (salida / e / "predicciones").mkdir(parents=True, exist_ok=True)
    (salida / "especificaciones").mkdir(parents=True, exist_ok=True)

    env_rob = pd.read_csv(base.CARPETA_BASE / "enviada" / "robustness_results.csv", float_precision="round_trip")
    filtradas = pd.read_csv(salida / "especificaciones" / "lecturas_filtradas.csv")

    filas, sens, sin_meteo = [], [], []
    t0 = time.time()
    for s in sistemas:
        ts = time.time()
        print(f"[{s}] ajustando...", flush=True)
        muestra_env = esp.leer_muestra_enviada(s)

        # Filas de la enviada: copia de WP0.
        for _, r in env_rob[env_rob["system"] == s].iterrows():
            filas.append({"system": s, "especificacion": "enviada", "config": r["config"],
                          **{c: r[c] for c in COLS_RES}, "error": ""})

        panel_f = esp.leer_panel(s, "filtrada", salida)
        panel = esp.leer_panel(s, "revisada", salida)
        paneles = {
            "filtrada": panel_f,
            "filtrada_mismas_fechas": panel_f[panel_f["date"].isin(muestra_env)].reset_index(drop=True),
            "revisada": panel,
            "revisada_mismas_fechas": panel[panel["date"].isin(muestra_env)].reset_index(drop=True),
            "revisada_lluvia_max": esp.leer_panel_especificacion(s, "revisada_lluvia_max", salida),
        }
        for nombre, p in paneles.items():
            for config in base.CONFIGURACIONES:
                res, err = ajustar(p, config)
                if err:
                    print(f"[{s}] ERROR {nombre} {config}: {err}", flush=True)
                filas.append(fila_resultado(s, nombre, config, res, err))
                if nombre in ("filtrada", "revisada") and res is not None:
                    res["diagnostics_df"].to_csv(salida / nombre / "predicciones" / f"{s}__{config}.csv", index=False)
        # Sensibilidad al mínimo de días por año (A_RF_RF sobre la revisada).
        for umbral in esp.UMBRALES_MIN_DIAS:
            p = esp.leer_panel_especificacion(s, f"min{umbral}", salida)
            res, err = ajustar(p, "A_RF_RF")
            if err:
                print(f"[{s}] ERROR min{umbral}: {err}", flush=True)
            sens.append(
                {
                    "system": s, "min_dias_anio": umbral,
                    "anios_conservados": "|".join(str(a) for a in sorted(p["year"].unique())),
                    "n_anios": int(p["year"].nunique()), "n_dias_panel": int(len(p)),
                    **{c: (res[c] if res is not None else np.nan) for c in COLS_RES},
                    "error": err,
                }
            )

        # Días que el panel conserva pero el estimador descarta por covariable ausente.
        for nombre, p in (("enviada", esp.leer_panel(s, "enviada")), ("filtrada", panel_f), ("revisada", panel)):
            falta = p[pipeline.FEATURES].isna()
            sel = falta.any(axis=1)
            for idx in p.index[sel]:
                sin_meteo.append(
                    {
                        "system": s, "especificacion": nombre, "date": p.at[idx, "date"],
                        "covariables_ausentes": "|".join(c for c in pipeline.FEATURES if falta.at[idx, c]),
                        "energy_kwh": p.at[idx, "energy_kwh"],
                    }
                )

        pd.DataFrame(filas).to_csv(salida / "especificaciones" / "resultados.csv", index=False)
        del paneles, panel, panel_f
        gc.collect()
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)

    resultados = pd.DataFrame(filas)
    orden = {e: i for i, e in enumerate(esp.ESPECIFICACIONES)}
    resultados["_s"] = resultados["system"].map(lambda x: pipeline.system_sort_key(x)[0])
    resultados["_e"] = resultados["especificacion"].map(orden)
    resultados["_c"] = resultados["config"].map({c: i for i, c in enumerate(base.CONFIGURACIONES)})
    resultados = resultados.sort_values(["_s", "_e", "_c"]).drop(columns=["_s", "_e", "_c"]).reset_index(drop=True)
    resultados.to_csv(salida / "especificaciones" / "resultados.csv", index=False)
    pd.DataFrame(sens).to_csv(salida / "sensibilidad_min_dias.csv", index=False)
    pd.DataFrame(sin_meteo, columns=["system", "especificacion", "date", "covariables_ausentes", "energy_kwh"]).to_csv(salida / "dias_sin_meteorologia.csv", index=False)
    grupos_meteorologia(sistemas).to_csv(salida / "grupos_meteorologia.csv", index=False)

    # Reconciliación (A_RF_RF): enviada, filtrada y revisada.
    rec = []
    for s in sistemas:
        a = resultados[(resultados.system == s) & (resultados.config == "A_RF_RF")].set_index("especificacion")
        env = set(esp.leer_predicciones(s, "enviada")["date"])
        rev = set(esp.leer_predicciones(s, "revisada", "A_RF_RF", salida)["date"])
        f = filtradas[filtradas.system == s].set_index("variable")["n_fuera_potencia_valida_2011_2021"]
        fila = {"system": s}
        for k in esp.ESPECIFICACIONES_PRINCIPALES:
            fila[f"plr_{k}"] = a.loc[k, "plr_pct"]
        fila["dif_filtrada_menos_enviada"] = fila["plr_filtrada"] - fila["plr_enviada"]
        fila["dif_revisada_menos_filtrada"] = fila["plr_revisada"] - fila["plr_filtrada"]
        fila["dif_revisada_menos_enviada"] = fila["plr_revisada"] - fila["plr_enviada"]
        for k in esp.ESPECIFICACIONES_PRINCIPALES:
            fila[f"n_obs_{k}"] = int(a.loc[k, "n_obs"])
        fila["n_dias_solo_enviada"] = len(env - rev)
        fila["n_dias_solo_revisada"] = len(rev - env)
        for k in esp.ESPECIFICACIONES_PRINCIPALES:
            fila[f"r2_energia_{k}"] = a.loc[k, "r2_nuisance_y"]
        for k in esp.ESPECIFICACIONES_PRINCIPALES:
            fila[f"r2_tiempo_{k}"] = a.loc[k, "r2_nuisance_d"]
        fila["lecturas_filtradas_ghi"] = int(f.get("ghi_wm2", 0))
        fila["lecturas_filtradas_temperatura"] = int(f.get("temp_c", 0))
        fila["lecturas_filtradas_lluvia"] = int(f.get("rainfall_mm", 0))
        rec.append(fila)
    pd.DataFrame(rec).to_csv(salida / "especificaciones" / "reconciliacion.csv", index=False)
    print(pd.DataFrame(rec).to_string())
    print(f"Tiempo total: {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()

