"""WP3: cuatro intervalos de incertidumbre por sistema (nominal, HAC, remuestreo por bloques, exclusión de un año).

Uso:
    .venv/Scripts/python.exe scripts/wp3_intervalos.py [--sistemas DS1 DS15 ...] [--salida CARPETA] [--sin-exclusion]

Lee las predicciones guardadas de WP0/WP1 (no reajusta nada salvo en la exclusión de un año, que reajusta
``A_RF_RF`` con ``base.ejecutar_configuracion``). La exclusión de un año es reanudable: omite los pares
sistema/especificación que ya están en ``exclusion_anio.csv``.
"""
from __future__ import annotations

import argparse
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
from soco_pv.revision import base, especificacion as esp, incertidumbre as inc  # noqa: E402

ESPECIFICACIONES = ("enviada", "revisada")
CARPETA_SALIDA = pipeline.PROJECT_ROOT / "revision_igpl" / "resultados" / "wp3_incertidumbre"
INTERVALOS = ("nominal", "hac365", "hac90", "hac_auto", "bootstrap")


def incluye_cero(inf: float, sup: float) -> bool:
    return bool(inf <= 0.0 <= sup)


def tabla_intervalos(sistemas, res, comprobaciones) -> pd.DataFrame:
    filas = []
    for s in sistemas:
        for e in ESPECIFICACIONES:
            for config in base.CONFIGURACIONES:
                t0 = time.time()
                r = res[(res.system == s) & (res.especificacion == e) & (res.config == config)]
                if len(r) != 1:
                    raise SystemExit(f"Resultado guardado ausente o duplicado: {s} {e} {config}")
                r = r.iloc[0]
                p = esp.leer_predicciones(s, e, config)
                d, yt, eps = (p[c].to_numpy(dtype=float) for c in ("D_tilde", "Y_tilde", "epsilon_hat"))
                sum_d2 = float(np.sum(d ** 2))
                theta = float(np.sum(d * yt) / sum_d2)
                me, ys = float(r["mean_energy"]), float(r["year_span"])
                psi = inc.psi_calendario(p["date"], d, eps)
                n_cal = len(psi)
                l_auto = inc.retardo_automatico(n_cal)

                se_nom = inc.se_nominal(d, eps)
                se_h = {
                    "hac365": inc.se_hac(psi, sum_d2, 365),
                    "hac90": inc.se_hac(psi, sum_d2, 90),
                    "hac_auto": inc.se_hac(psi, sum_d2, l_auto),
                }
                # Comprobación 1: nominal recalculado frente al guardado.
                ic_nom = inc.intervalo_plr(theta, se_nom, me, ys)
                ok_se = bool(np.isclose(se_nom, r["se"], rtol=1e-6, atol=0.0))
                ok_ic = bool(
                    np.isclose(ic_nom[0], r["ci_95_plr_low"], rtol=1e-6, atol=0.0)
                    and np.isclose(ic_nom[1], r["ci_95_plr_high"], rtol=1e-6, atol=0.0)
                )
                # Comprobación 2: HAC con L = 0 idéntico al nominal.
                se0 = inc.se_hac(psi, sum_d2, 0)
                ok_l0 = bool(np.isclose(se0, se_nom, rtol=1e-12, atol=0.0))
                ok_theta = bool(np.isclose(theta, r["theta"], rtol=1e-6, atol=0.0))
                comprobaciones.append(
                    {
                        "system": s, "especificacion": e, "config": config,
                        "se_nominal_recalculado": se_nom, "se_guardado": r["se"], "rel_se": abs(se_nom / r["se"] - 1),
                        "ok_se_nominal": ok_se, "ok_ic_nominal": ok_ic, "ok_hac_L0": ok_l0, "ok_theta": ok_theta,
                        "plr_recalculada": float(inc.plr_desde_theta(theta, me, ys)), "plr_guardada": r["plr_pct"],
                    }
                )
                bs = inc.remuestreo_bloques(p["date"], yt, d, me, ys)
                fila = {
                    "system": s, "especificacion": e, "config": config,
                    "plr_pct": float(r["plr_pct"]), "n_obs": int(len(p)), "n_cal": n_cal,
                    "se_nominal": se_nom, "se_hac365": se_h["hac365"], "se_hac90": se_h["hac90"],
                    "se_hac_auto": se_h["hac_auto"], "retardo_auto": l_auto, "se_bootstrap": bs["sd_theta"],
                }
                ics = {"nominal": ic_nom}
                for k in ("hac365", "hac90", "hac_auto"):
                    ics[k] = inc.intervalo_plr(theta, se_h[k], me, ys)
                ics["bootstrap"] = (bs["inf"], bs["sup"])
                for k in INTERVALOS:
                    fila[f"ic_{k}_inf"], fila[f"ic_{k}_sup"] = ics[k]
                fila["cociente_se_hac365_nominal"] = se_h["hac365"] / se_nom
                for k in INTERVALOS:
                    fila[f"incluye_cero_{k}"] = incluye_cero(*ics[k])
                filas.append(fila)
                print(f"[{s}] {e} {config} listo en {time.time() - t0:.1f} s", flush=True)
    return pd.DataFrame(filas)


def comprobaciones_externas(res, comprobaciones) -> None:
    """Statsmodels (DS1, DS15), reproducibilidad del remuestreo."""
    from statsmodels.stats import sandwich_covariance as sc

    for s in ("DS1", "DS15"):
        p = esp.leer_predicciones(s, "revisada", "A_RF_RF")
        psi = inc.psi_calendario(p["date"], p["D_tilde"].to_numpy(float), p["epsilon_hat"].to_numpy(float))
        for L in (90, 365):
            mio = inc.s_bartlett(psi, L)
            sm = float(np.squeeze(sc.S_hac_simple(psi[:, None], nlags=L, weights_func=sc.weights_bartlett)))
            comprobaciones.append(
                {"system": s, "especificacion": "revisada", "config": "A_RF_RF", "prueba": f"statsmodels_L{L}",
                 "valor_propio": mio, "valor_referencia": sm, "ok": bool(np.isclose(mio, sm, rtol=1e-9, atol=0.0))}
            )
    s = "DS1"
    p = esp.leer_predicciones(s, "revisada", "A_RF_RF")
    r = res[(res.system == s) & (res.especificacion == "revisada") & (res.config == "A_RF_RF")].iloc[0]
    args = (p["date"], p["Y_tilde"].to_numpy(float), p["D_tilde"].to_numpy(float), float(r["mean_energy"]), float(r["year_span"]))
    a, b = inc.remuestreo_bloques(*args), inc.remuestreo_bloques(*args)
    comprobaciones.append(
        {"system": s, "especificacion": "revisada", "config": "A_RF_RF", "prueba": "reproducibilidad_bootstrap",
         "valor_propio": a["inf"], "valor_referencia": b["inf"], "ok": bool(a == b)}
    )


def exclusion_anio(sistemas, res, ruta: Path, comprobaciones) -> None:
    # Comprobación: reajuste sin quitar ningún año reproduce la tasa guardada (DS1, DS21, revisada).
    for s in [x for x in ("DS1", "DS21") if x in sistemas]:
        panel = esp.leer_panel(s, "revisada")
        rr = base.ejecutar_configuracion(panel, "A_RF_RF")
        g = res[(res.system == s) & (res.especificacion == "revisada") & (res.config == "A_RF_RF")].iloc[0]
        dif = abs(rr["plr_pct"] - g["plr_pct"])
        comprobaciones.append(
            {"system": s, "especificacion": "revisada", "config": "A_RF_RF", "prueba": "reajuste_sin_quitar_anio",
             "valor_propio": rr["plr_pct"], "valor_referencia": g["plr_pct"], "dif_abs": dif,
             "ok": bool(np.isclose(rr["plr_pct"], g["plr_pct"], rtol=1e-9, atol=0.0))}
        )
        print(f"[{s}] reajuste sin quitar año: {rr['plr_pct']!r} vs {g['plr_pct']!r}", flush=True)

    hechos = set()
    if ruta.exists():
        prev = pd.read_csv(ruta)
        hechos = set(zip(prev["system"], prev["especificacion"]))
    for s in sistemas:
        for e in ESPECIFICACIONES:
            if (s, e) in hechos:
                continue
            t0 = time.time()
            panel = esp.leer_panel(s, e)
            muestra = esp.leer_predicciones(s, e, "A_RF_RF")
            anios = sorted(int(a) for a in muestra["year"].unique())
            filas = []
            for a in anios:
                sub = panel[panel["date"].dt.year != a].reset_index(drop=True)
                rr = base.ejecutar_configuracion(sub, "A_RF_RF")  # si falla, se propaga: lo diagnostica la sesión principal
                filas.append(
                    {"system": s, "especificacion": e, "anio_excluido": a, "plr_pct": rr["plr_pct"],
                     "n_obs": rr["n_obs"], "year_min": rr["year_min"], "year_max": rr["year_max"], "n_anios": len(anios)}
                )
            pd.DataFrame(filas).to_csv(ruta, mode="a", header=not ruta.exists(), index=False)
            print(f"[{s}] {e} exclusión de un año ({len(anios)} ajustes) en {time.time() - t0:.0f} s", flush=True)


def resumen_exclusion(res, ruta: Path) -> pd.DataFrame:
    ex = pd.read_csv(ruta, float_precision="round_trip")
    filas = []
    for (s, e), g in ex.groupby(["system", "especificacion"], sort=False):
        full = res[(res.system == s) & (res.especificacion == e) & (res.config == "A_RF_RF")].iloc[0]["plr_pct"]
        jk = inc.jackknife_anios(float(full), g["plr_pct"].to_numpy())
        imin, imax = g["plr_pct"].idxmin(), g["plr_pct"].idxmax()
        filas.append(
            {"system": s, "especificacion": e, "plr_pct_completa": float(full),
             "plr_min": g.at[imin, "plr_pct"], "anio_plr_min": int(g.at[imin, "anio_excluido"]),
             "plr_max": g.at[imax, "plr_pct"], "anio_plr_max": int(g.at[imax, "anio_excluido"]),
             "se_jackknife": jk["se"], "ic_jackknife_inf": jk["inf"], "ic_jackknife_sup": jk["sup"],
             "incluye_cero_jackknife": incluye_cero(jk["inf"], jk["sup"]), "n_anios": int(jk["g"])}
        )
    return pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", default=str(CARPETA_SALIDA))
    ap.add_argument("--sin-exclusion", action="store_true", help="omite la exclusión de un año")
    args = ap.parse_args()

    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    for s in sistemas:
        if s not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {s}")
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    res = esp.leer_resultados()
    comprobaciones: list[dict] = []
    t0 = time.time()

    intervalos = tabla_intervalos(sistemas, res, comprobaciones)
    intervalos.to_csv(salida / "intervalos.csv", index=False)
    comprobaciones_externas(res, comprobaciones)

    if not args.sin_exclusion:
        ruta_ex = salida / "exclusion_anio.csv"
        exclusion_anio(sistemas, res, ruta_ex, comprobaciones)
        resumen_ex = resumen_exclusion(res, ruta_ex)
        resumen_ex.to_csv(salida / "exclusion_anio_resumen.csv", index=False)

        r = intervalos[(intervalos.especificacion == "revisada") & (intervalos.config == "A_RF_RF")]
        cols = ["system", "plr_pct", "n_obs", "n_cal", "cociente_se_hac365_nominal"]
        for k in INTERVALOS:
            cols += [f"ic_{k}_inf", f"ic_{k}_sup", f"incluye_cero_{k}"]
        r = r[cols].merge(
            resumen_ex[resumen_ex.especificacion == "revisada"][
                ["system", "ic_jackknife_inf", "ic_jackknife_sup", "incluye_cero_jackknife"]
            ],
            on="system", how="left",
        )
        r.to_csv(salida / "resumen.csv", index=False)

    pd.DataFrame(comprobaciones).to_csv(salida / "comprobaciones.csv", index=False)
    print(f"Tiempo total: {time.time() - t0:.0f} s")
    print(f"Args: --sistemas {' '.join(sistemas)} --salida {salida}")


if __name__ == "__main__":
    main()

