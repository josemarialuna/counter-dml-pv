"""WP5-A: diagnóstico de las alarmas con los datos diarios guardados (especificación ``revisada``).

Uso:
    .venv/Scripts/python.exe scripts/wp5_diagnostico_alarmas.py [--sistemas DS1 DS15 ...] [--salida CARPETA]

Entradas: predicciones, panel e indicadores diarios de ``revision_igpl/resultados/wp1_auditoria`` y su
``especificaciones/resultados.csv``. No lee los datos de cinco minutos. Semillas: las de ``pipeline`` (sin cambios).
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
from soco_pv.revision import base, diagnostico as dg, especificacion as esp  # noqa: E402

SALIDA = ROOT / "revision_igpl" / "resultados" / "wp5_diagnostico"
CONFIGS = ("A_RF_RF", "B_Ridge_Ridge")
SISTEMAS_REPRODUCCION = ("DS8", "DS18")


def ajustar(panel: pd.DataFrame, config: str):
    try:
        return base.ejecutar_configuracion(panel.reset_index(drop=True), config), ""
    except Exception as e:  # se registra y lo revisa la sesión principal
        return None, f"{type(e).__name__}: {e}"


def controles_sinteticos() -> pd.DataFrame:
    """Series sintéticas de 60 meses para comprobar el ajuste de forma (ruido pequeño, semilla fija)."""
    rng = np.random.default_rng(20240607)
    meses = pd.date_range("2015-01-01", periods=60, freq="MS")
    centro = meses + pd.to_timedelta(meses.days_in_month / 2.0, unit="D")
    tau = ((centro - centro[0]).total_seconds() / (365.25 * 86400.0)).to_numpy()
    ruido = lambda: rng.normal(0, 0.02, len(meses))  # noqa: E731
    casos = {}
    casos["recta"] = 1.0 - 0.8 * tau + ruido()
    f_real = pd.Timestamp("2018-03-01")
    tc = (f_real - centro[0]).total_seconds() / (365.25 * 86400.0)
    casos["escalon"] = np.where(tau >= tc, -3.0, 0.0) + ruido()
    casos["dos_tramos"] = 1.0 - 0.2 * tau + (-1.5) * np.maximum(0, tau - tc) + ruido()
    esperado = {"recta": "M1", "escalon": "M2", "dos_tramos": "M3"}
    filas = []
    for nombre, r in casos.items():
        g = pd.DataFrame({"inicio_mes": meses, "centro": centro, "tau": tau, "r": r})
        o = dg.ajustar_forma(g)
        dif_meses = abs((o["fecha_cambio_M2"] - f_real).days) / 30.44 if nombre == "escalon" else np.nan
        ok = o["modelo_preferido"] == esperado[nombre] and (nombre != "escalon" or dif_meses <= 1.0)
        filas.append(
            {
                "caso": nombre, "esperado": esperado[nombre], "modelo_preferido": o["modelo_preferido"],
                "bic_M1": o["bic_M1"], "bic_M2": o["bic_M2"], "bic_M3": o["bic_M3"],
                "fecha_cambio_M2": o["fecha_cambio_M2"], "fecha_cambio_real": f_real if nombre != "recta" else pd.NaT,
                "dif_meses_fecha_M2": dif_meses, "pasa": bool(ok),
            }
        )
    return pd.DataFrame(filas)


def figura(unido: pd.DataFrame, mensual: pd.DataFrame, ruta: Path, sistema: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    x = mensual["mes"]
    ax[0].plot(x, mensual["energia_media"], label="energía media")
    ax[0].plot(x, mensual["y_hat_oof_media"], label="y_hat_oof media")
    ax[0].set_ylabel("kWh/día"); ax[0].legend(); ax[0].set_title(f"{sistema} (revisada, A_RF_RF)")
    ax[1].plot(x, mensual["Y_tilde_mediana"], color="k")
    ax[1].axhline(0, color="gray", lw=0.5); ax[1].set_ylabel("mediana Y_tilde (kWh)")
    ax[2].plot(x, mensual["pct_produccion_completa"], label="producción completa")
    ax[2].plot(x, mensual["pct_cobertura_completa"], label="cobertura completa")
    ax[2].set_ylabel("% de días"); ax[2].legend()
    fig.tight_layout()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=90)
    plt.close(fig)


def fila_ajuste(system, variante, config, res, err, panel_final, motivo=""):
    return {
        "system": system, "variante": variante, "config": config,
        "plr_pct": res["plr_pct"] if res is not None else np.nan,
        "n_obs": res["n_obs"] if res is not None else np.nan,
        "anios_conservados": "|".join(str(int(a)) for a in sorted(panel_final["year"].unique())),
        "r2_nuisance_y": res["r2_nuisance_y"] if res is not None else np.nan,
        "motivo_sin_estimacion": motivo or err,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", default=str(SALIDA))
    args = ap.parse_args()
    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    for s in sistemas:
        if s not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {s}")
    salida = Path(args.salida)
    (salida / "figuras").mkdir(parents=True, exist_ok=True)
    print(f"Orden: wp5_diagnostico_alarmas.py --sistemas {' '.join(sistemas)} --salida {salida}", flush=True)

    # Control del ajuste de forma.
    ctrl = controles_sinteticos()
    ctrl.to_csv(salida / "controles_forma_sinteticos.csv", index=False)
    print(ctrl.to_string(), flush=True)
    if not ctrl["pasa"].all():
        raise SystemExit("Fallan los controles sintéticos del ajuste de forma; no se continúa.")

    res_g = esp.leer_resultados()
    res_g = res_g[res_g["especificacion"] == "revisada"]
    t0 = time.time()
    mensuales, anuales, formas, dias_c, sin_ep, repro = [], [], [], [], [], []
    for s in sistemas:
        ts = time.time()
        pred = esp.leer_predicciones(s, "revisada", "A_RF_RF")
        ind = esp.leer_indicadores(s)
        panel = esp.leer_panel(s, "revisada")
        unido = dg.unir_predicciones_indicadores(pred, ind)
        falta = dg.fraccion_sin_indicador(unido)
        if falta > 0.01:
            raise SystemExit(f"[{s}] {100 * falta:.2f} % de los días de la muestra sin indicadores (> 1 %). Se detiene.")
        mens = dg.series_periodo(unido, s, "mes")
        anu = dg.series_periodo(unido, s, "anio")
        mensuales.append(mens); anuales.append(anu)
        figura(unido, mens, salida / "figuras" / f"{s}.png", s)

        plr = res_g[(res_g["system"] == s)].set_index("config")
        n_obs_guardado = int(plr.loc["A_RF_RF", "n_obs"])
        if int(anu["n_dias"].sum()) != n_obs_guardado:
            raise SystemExit(f"[{s}] suma de días anuales {anu['n_dias'].sum()} != n_obs guardado {n_obs_guardado}")

        # Forma.
        g = dg.serie_r_mensual(pred)
        f = dg.ajustar_forma(g)
        formas.append({"system": s, **f})

        # Reproducción de la tasa guardada.
        if s in SISTEMAS_REPRODUCCION:
            r, err = ajustar(panel, "A_RF_RF")
            guardado = float(plr.loc["A_RF_RF", "plr_pct"])
            dif = abs(r["plr_pct"] - guardado) if r is not None else np.nan
            ok = r is not None and dif <= 1e-9 * max(1.0, abs(guardado))
            repro.append({"system": s, "plr_guardado": guardado, "plr_reajustado": r["plr_pct"] if r else np.nan,
                          "dif_abs": dif, "reproduce_9_digitos": bool(ok), "error": err})
            print(f"[{s}] reproducción: guardado {guardado!r} reajustado {r['plr_pct'] if r else None!r} dif {dif}", flush=True)
            if not ok:
                pd.DataFrame(repro).to_csv(salida / "reproduccion_tasa.csv", index=False)
                raise SystemExit(f"[{s}] no se reproduce la tasa guardada. Se detiene.")

        # Tasa con días completos.
        for variante, con_prod in (("cobertura", False), ("cobertura_produccion", True)):
            p = dg.quitar_anios_cortos(dg.restringir_dias_completos(panel, ind, con_prod))
            for config in CONFIGS:
                if p["year"].nunique() < dg.MIN_ANIOS:
                    motivo = f"quedan {p['year'].nunique()} años con >= {dg.MIN_DIAS_ANIO} días (< {dg.MIN_ANIOS})"
                    dias_c.append(fila_ajuste(s, variante, config, None, "", p, motivo))
                    continue
                r, err = ajustar(p, config)
                if err:
                    print(f"[{s}] ERROR {variante} {config}: {err}", flush=True)
                dias_c.append(fila_ajuste(s, variante, config, r, err, p))

        # Tasa sin episodios.
        if s in dg.EPISODIOS:
            p = dg.quitar_episodios(panel, s)
            for config in CONFIGS:
                r, err = ajustar(p, config)
                if err:
                    print(f"[{s}] ERROR sin episodio {config}: {err}", flush=True)
                sin_ep.append(
                    {
                        "system": s, "config": config, "plr_revisada": float(plr.loc[config, "plr_pct"]),
                        "plr_sin_episodio": r["plr_pct"] if r else np.nan,
                        "n_obs": r["n_obs"] if r else np.nan,
                        "dias_por_anio": dg.texto_dias_por_anio(p),
                        "r2_nuisance_y": r["r2_nuisance_y"] if r else np.nan, "error": err,
                    }
                )
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)
        # Guardado incremental.
        pd.concat(mensuales).to_csv(salida / "series_mensuales.csv", index=False)
        pd.concat(anuales).to_csv(salida / "series_anuales.csv", index=False)
        pd.DataFrame(formas).to_csv(salida / "forma.csv", index=False)
        pd.DataFrame(dias_c).to_csv(salida / "tasa_dias_completos.csv", index=False)
        pd.DataFrame(sin_ep).to_csv(salida / "tasa_sin_episodio.csv", index=False)
        pd.DataFrame(repro).to_csv(salida / "reproduccion_tasa.csv", index=False)

    # Resumen por sistema de días completos.
    dc = pd.DataFrame(dias_c)
    resumen = []
    for s in sistemas:
        a = dc[(dc.system == s) & (dc.config == "A_RF_RF")].set_index("variante")
        rev = float(res_g[(res_g.system == s) & (res_g.config == "A_RF_RF")]["plr_pct"].iloc[0])
        pc, pcp = a.loc["cobertura", "plr_pct"], a.loc["cobertura_produccion", "plr_pct"]
        resumen.append({"system": s, "plr_revisada": rev, "plr_cobertura": pc, "plr_cobertura_produccion": pcp,
                        "componente_disponibilidad": rev - pcp})
    pd.DataFrame(resumen).to_csv(salida / "tasa_dias_completos_por_sistema.csv", index=False)

    # Cociente mensual de Yulara.
    m = pd.concat(mensuales)
    yul = [s for s in sistemas if s in {f"DS{i}" for i in range(15, 22)}]
    if yul:
        t = m[m.system.isin(yul)].pivot(index="mes", columns="system", values="cociente_energia_prediccion")
        t = t.loc[(t.index >= "2019-01-01") & (t.index <= "2021-12-31")]
        t.to_csv(salida / "yulara_cociente_mensual.csv")
    print(f"Tiempo total: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

