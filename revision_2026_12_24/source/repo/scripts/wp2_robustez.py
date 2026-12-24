"""WP2: aportación de DML y robustez (estimadores simples, diagnóstico del tiempo, rejilla de modelos, pliegues,
escala de tiempo, denominador, semillas y verificación).

Uso:
    .venv/Scripts/python.exe scripts/wp2_robustez.py [--sistemas DS1 DS15 ...] [--salida CARPETA] [--tablas estimadores ...]

Tablas: estimadores, diagnostico_tiempo, rejilla, pliegues, escala_tiempo, denominador, semillas, verificacion.
Lee los paneles y predicciones guardados (WP0/WP1); no lee los datos de cinco minutos. No modifica ``pipeline.py``.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import r2_score

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import base, especificacion as esp, estimadores as est  # noqa: E402

SALIDA_DEFECTO = ROOT / "revision_igpl" / "resultados" / "wp2_robustez"
ESPECIFICACIONES = ("enviada", "revisada")
TABLAS = ("estimadores", "diagnostico_tiempo", "rejilla", "pliegues", "escala_tiempo", "denominador", "semillas", "verificacion")
COLS_RES = [
    "theta", "se", "t_stat", "p_value", "plr_pct", "ci_95_plr_low", "ci_95_plr_high", "var_d_tilde",
    "r2_nuisance_y", "r2_nuisance_d", "n_obs", "year_min", "year_max", "year_span", "mean_energy",
]
REJILLA = [("rf", "rf"), ("rf", "ridge"), ("ridge", "rf"), ("ridge", "ridge"), ("gb", "gb")]
PAREJAS_PLIEGUES = [("rf", "rf"), ("ridge", "ridge")]
SEMILLAS = tuple(range(10))

_CACHE_PANEL: dict = {}
_CACHE_AJUSTE: dict = {}


def panel(sistema: str, espec: str) -> pd.DataFrame:
    clave = (sistema, espec)
    if clave not in _CACHE_PANEL:
        _CACHE_PANEL.clear()  # solo se conserva el último panel (memoria)
        _CACHE_PANEL[clave] = esp.leer_panel(sistema, espec)
    return _CACHE_PANEL[clave]


def ajustar(sistema, espec, my, md, pliegues="bloques5", escala="anio", semilla=42):
    """Devuelve (resultado o None, error). Memoriza ajustes repetidos dentro de la corrida."""
    clave = (sistema, espec, my, md, pliegues, escala, semilla)
    if clave not in _CACHE_AJUSTE:
        try:
            res = est.estimar_dml_general(panel(sistema, espec), modelo_y=my, modelo_d=md, pliegues=pliegues, escala=escala, semilla=semilla)
            _CACHE_AJUSTE[clave] = ({k: v for k, v in res.items() if k not in ("diagnostics_df",)}, "")
        except Exception as e:  # se registra y lo revisa la sesión principal
            _CACHE_AJUSTE[clave] = (None, f"{type(e).__name__}: {e}")
    return _CACHE_AJUSTE[clave]


def fila_res(res) -> dict:
    return {c: (res[c] if res is not None else np.nan) for c in COLS_RES}


def guardar(df: pd.DataFrame, salida: Path, nombre: str) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    df.to_csv(salida / nombre, index=False, float_format="%.17g")
    print(f"  escrito {nombre}: {len(df)} filas", flush=True)


def resultados_guardados() -> pd.DataFrame:
    return esp.leer_resultados()


# ----------------------------------------------------------------------------- 1. estimadores
def tabla_estimadores(sistemas, salida):
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for config in base.CONFIGURACIONES:
                fila = {"system": s, "especificacion": espec, "config": config, "error": ""}
                try:
                    r = est.estimadores_simples(esp.leer_predicciones(s, espec, config))
                    fila.update(
                        n_obs=r["n_obs"], plr_A=r["plr_A"], plr_L=r["plr_L"], plr_B=r["plr_B"], plr_C=r["plr_C"],
                        plr_C_con_constante=r["plr_C_con_constante"], ratio_B_sobre_C=r["plr_B"] / r["plr_C"],
                        var_D=r["var_D"], var_D_tilde=r["var_D_tilde"],
                    )
                except Exception as e:
                    fila["error"] = f"{type(e).__name__}: {e}"
                filas.append(fila)
    df = pd.DataFrame(filas)
    guardar(df, salida, "estimadores.csv")


# ----------------------------------------------------------------------------- 2. diagnóstico del tiempo
def tabla_diagnostico_tiempo(sistemas, salida):
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for config in base.CONFIGURACIONES:
                fila = {"system": s, "especificacion": espec, "config": config, "error": ""}
                try:
                    p = esp.leer_predicciones(s, espec, config)
                    D = p["D_normalized"].to_numpy(dtype=float)
                    dh = p["d_hat_oof"].to_numpy(dtype=float)
                    f = p["fold"].to_numpy()
                    triv = np.zeros_like(D)
                    for k in np.unique(f):
                        triv[f == k] = D[f != k].mean()
                    sse_hat, sse_triv = float(np.sum((D - dh) ** 2)), float(np.sum((D - triv) ** 2))
                    fila.update(
                        n_obs=len(D), r2_tiempo=float(r2_score(D, dh)), r2_trivial=float(r2_score(D, triv)),
                        var_d_tilde=float(np.var(D - dh, ddof=1)), var_residuo_trivial=float(np.var(D - triv, ddof=1)),
                        mejora_sobre_trivial=1.0 - sse_hat / sse_triv,
                    )
                except Exception as e:
                    fila["error"] = f"{type(e).__name__}: {e}"
                filas.append(fila)
    guardar(pd.DataFrame(filas), salida, "diagnostico_tiempo.csv")


# ----------------------------------------------------------------------------- 3. rejilla de modelos
def _nombre_config(my, md):
    for nombre, (a, b) in base.CONFIGURACIONES.items():
        if (a, b) == (my, md):
            return nombre
    return f"{my}_{md}"


def tabla_rejilla(sistemas, salida):
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for my, md in REJILLA:
                res, err = ajustar(s, espec, my, md)
                fila = {"system": s, "especificacion": espec, "config": _nombre_config(my, md), **fila_res(res)}
                fila.update(modelo_y=my, modelo_d=md, error=err)
                filas.append(fila)
        print(f"  rejilla {s} hecho", flush=True)
    guardar(pd.DataFrame(filas), salida, "rejilla_modelos.csv")


# ----------------------------------------------------------------------------- 4. pliegues
def tabla_pliegues(sistemas, salida):
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for esquema in est.ESQUEMAS_PLIEGUES:
                for my, md in PAREJAS_PLIEGUES:
                    res, err = ajustar(s, espec, my, md, pliegues=esquema)
                    fila = {"system": s, "especificacion": espec, "esquema": esquema, "modelo_y": my, "modelo_d": md, **fila_res(res)}
                    fila["n_pliegues"] = len(res["pliegues"]) if res is not None else np.nan
                    fila["error"] = err
                    filas.append(fila)
        print(f"  pliegues (tasas) {s} hecho", flush=True)
    guardar(pd.DataFrame(filas), salida, "pliegues_tasas.csv")

    # fechas de los pliegues: no dependen del modelo
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for esquema in est.ESQUEMAS_PLIEGUES:
                base_fila = {"system": s, "especificacion": espec, "esquema": esquema}
                try:
                    p = panel(s, espec).dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"]).reset_index(drop=True)
                    fechas = pd.to_datetime(p["date"])
                    lista = est.generar_pliegues(fechas, esquema)
                    est.comprobar_pliegues(fechas, esquema, lista)
                    for i, pl in enumerate(lista, start=1):
                        ft = fechas.iloc[pl["test"]]
                        est_cuenta = ft.dt.month.map(est.ESTACIONES).value_counts()
                        filas.append(
                            {
                                **base_fila, "fold": i, "etiqueta": pl["etiqueta"], "fecha_min_test": ft.min(), "fecha_max_test": ft.max(),
                                "n_test": len(pl["test"]), "n_train": len(pl["train"]),
                                "anios_test": "|".join(str(a) for a in sorted(ft.dt.year.unique())),
                                **{f"dias_{e}": int(est_cuenta.get(e, 0)) for e in ("DEF", "MAM", "JJA", "SON")},
                                "error": "",
                            }
                        )
                except Exception as e:
                    filas.append({**base_fila, "error": f"{type(e).__name__}: {e}"})
    guardar(pd.DataFrame(filas), salida, "pliegues_fechas.csv")


# ----------------------------------------------------------------------------- 5. escala de tiempo
def tabla_escala(sistemas, salida):
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for my, md in PAREJAS_PLIEGUES:
                ra, ea = ajustar(s, espec, my, md, escala="anio")
                rf, ef = ajustar(s, espec, my, md, escala="fecha")
                filas.append(
                    {
                        "system": s, "especificacion": espec, "modelo_y": my, "modelo_d": md,
                        "plr_anio": ra["plr_pct"] if ra else np.nan, "plr_fecha": rf["plr_pct"] if rf else np.nan,
                        "span_anio": ra["year_span"] if ra else np.nan, "span_fecha": rf["year_span"] if rf else np.nan,
                        "error": " | ".join(x for x in (ea, ef) if x),
                    }
                )
        print(f"  escala {s} hecho", flush=True)
    guardar(pd.DataFrame(filas), salida, "escala_tiempo.csv")


# ----------------------------------------------------------------------------- 6. denominador
def tabla_denominador(sistemas, salida):
    res = resultados_guardados()
    filas = []
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            for config in base.CONFIGURACIONES:
                fila = {"system": s, "especificacion": espec, "config": config, "error": ""}
                try:
                    r = res[(res.system == s) & (res.especificacion == espec) & (res.config == config)].iloc[0]
                    p = esp.leer_predicciones(s, espec, config)
                    theta, span, media = float(r["theta"]), float(r["year_span"]), float(r["mean_energy"])
                    e1 = float(p.loc[p["year"] == p["year"].min(), "energy_kwh"].mean())
                    e0 = media - theta * float(p["D_normalized"].mean())
                    fila.update(
                        theta=theta, year_span=span, mean_energy=media, E1_primer_anio=e1, E0_nivel_inicial=e0,
                        plr_media_ventana=float(r["plr_pct"]),
                        plr_primer_anio_observado=-(theta / span) / e1 * 100.0,
                        plr_nivel_inicial_ajustado=-(theta / span) / e0 * 100.0,
                    )
                except Exception as e:
                    fila["error"] = f"{type(e).__name__}: {e}"
                filas.append(fila)
    guardar(pd.DataFrame(filas), salida, "denominador.csv")


# ----------------------------------------------------------------------------- 7. semillas
def tabla_semillas(sistemas, salida):
    guardadas = resultados_guardados()
    filas = []
    for s in sistemas:
        for semilla in SEMILLAS:
            res, err = ajustar(s, "revisada", "rf", "rf", semilla=semilla)
            filas.append({"system": s, "especificacion": "revisada", "config": "A_RF_RF", "semilla": semilla,
                          "theta": res["theta"] if res else np.nan, "plr_pct": res["plr_pct"] if res else np.nan, "error": err})
        print(f"  semillas {s} hecho", flush=True)
    larga = pd.DataFrame(filas)
    guardar(larga, salida, "semillas.csv")
    resumen = []
    for s, g in larga.groupby("system", sort=False):
        v = g["plr_pct"].dropna()
        ref = guardadas[(guardadas.system == s) & (guardadas.especificacion == "revisada") & (guardadas.config == "A_RF_RF")]["plr_pct"].iloc[0]
        resumen.append(
            {
                "system": s, "n_semillas": len(v), "plr_min": v.min(), "plr_max": v.max(), "plr_rango": v.max() - v.min(),
                "plr_desv_tipica": v.std(ddof=1) if len(v) > 1 else np.nan, "plr_semilla42_guardada": float(ref),
                "error": " | ".join(sorted(set(x for x in g["error"] if x))),
            }
        )
    guardar(pd.DataFrame(resumen), salida, "semillas_resumen.csv")


# ----------------------------------------------------------------------------- verificación
def tabla_verificacion(sistemas, salida):
    filas = []
    res = resultados_guardados()

    def reg(prueba, sistema, detalle, valor, ok):
        filas.append({"prueba": prueba, "system": sistema, "detalle": detalle, "valor": valor, "ok": ok})

    # 1) equivalencia con pipeline.estimar_dml (revisada)
    for s in [x for x in ("DS1", "DS8", "DS15") if x in sistemas] or sistemas[:1]:
        p = esp.leer_panel(s, "revisada")
        for my, md in (("ridge", "ridge"), ("rf", "rf")):
            a = pipeline.estimar_dml(p, pipeline.FEATURES, 5, 200, my, md)
            b = est.estimar_dml_general(p, modelo_y=my, modelo_d=md)
            rel = abs(a["theta"] - b["theta"]) / abs(a["theta"])
            # con bosque, el propio pipeline difiere de sí mismo ~1e-16 entre ejecuciones (suma paralela de árboles, n_jobs=-1)
            ok = bool(np.isclose(a["theta"], b["theta"], rtol=1e-12, atol=0.0))
            reg("equivalencia_estimar_dml_theta", s, f"{my}/{md} (diferencia relativa; ok = rtol 1e-12)", rel, ok)
            if my == "rf":
                a2 = pipeline.estimar_dml(p, pipeline.FEATURES, 5, 200, my, md)
                reg("repetibilidad_pipeline_theta", s, f"{my}/{md} pipeline contra sí mismo (diferencia relativa)", abs(a["theta"] - a2["theta"]) / abs(a["theta"]), True)
    # 2) plr_C frente a resultados.csv
    est_csv = pd.read_csv(salida / "estimadores.csv", float_precision="round_trip") if (salida / "estimadores.csv").exists() else None
    if est_csv is not None:
        m = est_csv.merge(res, on=["system", "especificacion", "config"], how="inner")
        m = m[m.system.isin(sistemas)]
        ok = np.isclose(m["plr_C"], m["plr_pct"], rtol=1e-9, atol=0.0)
        reg("plr_C_vs_resultados", "*", f"{len(m)} combinaciones; maxima diferencia relativa", float((abs(m["plr_C"] - m["plr_pct"]) / abs(m["plr_pct"])).max()), bool(ok.all()))
    # 3) rejilla frente a resultados.csv
    rej = pd.read_csv(salida / "rejilla_modelos.csv", float_precision="round_trip") if (salida / "rejilla_modelos.csv").exists() else None
    if rej is not None:
        m = rej.merge(res, on=["system", "especificacion", "config"], how="inner", suffixes=("", "_g"))
        for nombre in ("B_Ridge_Ridge", "A_RF_RF", "C_RF_Ridge"):
            mm = m[m.config == nombre]
            dif = (mm["plr_pct"] - mm["plr_pct_g"]).abs()
            if nombre == "B_Ridge_Ridge":
                reg("rejilla_vs_resultados", "*", nombre + " (rtol=1e-9)", float((dif / mm["plr_pct_g"].abs()).max()), bool(np.isclose(mm["plr_pct"], mm["plr_pct_g"], rtol=1e-9, atol=0).all()))
            else:
                reg("rejilla_vs_resultados", "*", nombre + " diferencia maxima en puntos", float(dif.max()), True)
                for espec in ESPECIFICACIONES:
                    d2 = dif[mm.especificacion == espec]
                    reg("rejilla_vs_resultados", "*", f"{nombre} {espec} diferencia maxima en puntos", float(d2.max()), True)
    # 4) esquemas de pliegues
    for s in sistemas:
        for espec in ESPECIFICACIONES:
            p = panel(s, espec).dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"]).reset_index(drop=True)
            for esquema in est.ESQUEMAS_PLIEGUES:
                try:
                    lista = est.generar_pliegues(p["date"], esquema)
                    est.comprobar_pliegues(p["date"], esquema, lista)
                    reg("pliegues", s, f"{espec} {esquema}", len(lista), True)
                except AssertionError as e:
                    reg("pliegues", s, f"{espec} {esquema}: {e}", np.nan, False)
    # 5) sin error / tasas > 50 en revisada
    for nombre in ("rejilla_modelos", "pliegues_tasas", "escala_tiempo", "semillas"):
        ruta = salida / f"{nombre}.csv"
        if not ruta.exists():
            continue
        t = pd.read_csv(ruta, float_precision="round_trip")
        rev = t[t.especificacion == "revisada"]
        n_err = int(rev["error"].notna().sum())
        reg("errores_revisada", "*", nombre, n_err, n_err == 0)
        cols = [c for c in ("plr_pct", "plr_anio", "plr_fecha") if c in rev.columns]
        mx = float(rev[cols].abs().max().max())
        reg("tasa_maxima_abs_revisada", "*", nombre, mx, mx <= 50)
    guardar(pd.DataFrame(filas), salida, "verificacion.csv")


FUNCIONES = {
    "estimadores": tabla_estimadores, "diagnostico_tiempo": tabla_diagnostico_tiempo, "rejilla": tabla_rejilla,
    "pliegues": tabla_pliegues, "escala_tiempo": tabla_escala, "denominador": tabla_denominador,
    "semillas": tabla_semillas, "verificacion": tabla_verificacion,
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="*", default=sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key))
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    ap.add_argument("--tablas", nargs="*", default=list(TABLAS), choices=TABLAS)
    a = ap.parse_args()
    print(f"wp2_robustez.py --sistemas {' '.join(a.sistemas)} --salida {a.salida} --tablas {' '.join(a.tablas)}", flush=True)
    for t in TABLAS:
        if t in a.tablas:
            t0 = time.time()
            print(f"[{t}]", flush=True)
            FUNCIONES[t](a.sistemas, a.salida)
            print(f"  {t}: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

