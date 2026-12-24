"""WP4-A: genera las tablas del generador de series simuladas y las 16 series de ejemplo (repetición 0).

Uso:
    .venv/Scripts/python.exe scripts/wp4_generador.py [--salida CARPETA]

No ajusta bosques aleatorios. Semillas: np.random.default_rng([42, emplazamiento, repetición]) (ruido común a los escenarios).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.revision import simulacion as sim  # noqa: E402

COLS_ESTIMADOR = ["energy_kwh", "ghi_mean", "temp_mean", "rainfall", "year"]


def comprobar(cond: bool, texto: str) -> None:
    print(("OK   " if cond else "FALLA ") + texto)
    if not cond:
        raise SystemExit(f"Comprobación fallida: {texto}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(ROOT / "revision_igpl" / "resultados" / "wp4_simulacion"))
    args = ap.parse_args()
    salida = Path(args.salida)
    (salida / "ejemplos").mkdir(parents=True, exist_ok=True)
    print(f"wp4_generador.py --salida {salida}; emplazamientos {list(sim.EMPLAZAMIENTOS)}")

    base_rows, don_rows, mask_tablas, ver_rows, ctrl_rows = [], [], [], [], []
    for emp, info in sim.EMPLAZAMIENTOS.items():
        cal = sim.calibrar(emp)
        n_serie, n_cal = len(cal.serie), len(cal.dias_calibracion)
        base_rows.append({
            "emplazamiento": emp, "sistema_base": cal.sistema, "n_dias_serie": n_serie, "n_dias_calibracion": n_cal,
            "k": cal.k, "a": cal.a, "b": cal.b, "b_pct_anio": 100.0 * cal.b, "r2_niveles": cal.r2_niveles,
            "sd_e": cal.sd_e, "ac1_e": cal.ac1_e,
        })
        if cal.r2_niveles < 0.3:
            raise SystemExit(f"PARADA: R2 en niveles {cal.r2_niveles} < 0,3 en {emp}")
        if n_cal < n_serie / 2:
            raise SystemExit(f"PARADA: días de calibración {n_cal} < mitad de la serie {n_serie} en {emp}")
        for t, d in cal.donantes.items():
            if len(d) < 3:
                raise SystemExit(f"PARADA: tramo {t} de {emp} con {len(d)} donantes (<3)")
            for an, n in sorted(d.items()):
                don_rows.append({"emplazamiento": emp, "tramo": t, "dias_tramo": f"{sim.TRAMOS[t-1][0]}-{sim.TRAMOS[t-1][1]}",
                                 "anio_donante": an, "dias_calibracion": n})
        masc, tabla = sim.mascara_huecos(emp)
        mask_tablas.append(tabla)

        for esc in sim.ESCENARIOS:
            v = sim.verdad(emp, esc)
            comp = sim._componentes(emp, esc)
            lg = comp["L"] * comp["g"]
            s0 = sim.simular(emp, esc, 0, ruido=False)
            ver_rows.append({
                "emplazamiento": emp, "escenario": esc, "n_dias": len(comp), **v,
                "min_Lg": float(lg.min()), "max_Lg": float(lg.max()),
                "tasa_estimador_a_sin_ruido": sim.tasa_estimador_a(s0),
            })
            ej = sim.simular(emp, esc, 0)
            ej.to_csv(salida / "ejemplos" / f"{emp}__{esc}__rep0.csv", index=False)

        for rep in range(20):
            s = sim.simular(emp, "lineal_0", rep)
            ctrl_rows.append({
                "emplazamiento": emp, "rep": rep, "media_rho": float(np.exp(s["e_sim"]).mean()),
                "sd_e": float(s["e_sim"].std(ddof=1)), "ac1_e": sim._ac1(s["date"], s["e_sim"].to_numpy()),
            })

    pd.DataFrame(base_rows).to_csv(salida / "base_modelo_fisico.csv", index=False)
    pd.DataFrame(don_rows).to_csv(salida / "donantes.csv", index=False)
    pd.concat(mask_tablas).to_csv(salida / "mascara_huecos.csv", index=False)
    ver = pd.DataFrame(ver_rows)
    ver.to_csv(salida / "escenarios_verdad.csv", index=False)
    pd.DataFrame(ctrl_rows).to_csv(salida / "control_ruido.csv", index=False)

    # ---- comprobaciones
    for emp in sim.EMPLAZAMIENTOS:
        for esc in sim.ESCENARIOS:
            a = sim.simular(emp, esc, 3)
            b = sim.simular(emp, esc, 3)
            comprobar(a.equals(b), f"determinismo {emp} {esc}")
        for esc, r in sim.R_LINEAL.items():
            f = ver[(ver.emplazamiento == emp) & (ver.escenario == esc)].iloc[0]
            comp = sim._componentes(emp, esc)
            teor = 100 * r / (1 - r * comp["tau"].mean())
            print(f"  {emp} {esc}: total={f.verdad_total:.6f} subyacente={f.verdad_subyacente:.6f} teorico={teor:.6f}")
            comprobar(f.verdad_total == f.verdad_subyacente, f"verdad_total == verdad_subyacente {emp} {esc}")
            comprobar(abs(f.verdad_total - teor) < 0.05, f"verdad cercana a 100r/(1-r*media tau) {emp} {esc}")
        ref = sim.simular(emp, "lineal_0", 5).set_index("date")["e_sim"]
        for esc in ("lineal_1", "parada", "salto", "huecos"):
            o = sim.simular(emp, esc, 5).set_index("date")["e_sim"]
            comprobar(bool(np.array_equal(o.to_numpy(), ref.reindex(o.index).to_numpy())), f"e_sim común lineal_0 vs {esc} {emp}")
        s = sim.simular(emp, "sensor", 5)
        l0 = sim.simular(emp, "lineal_0", 5)
        comprobar(bool(np.array_equal(s["energy_kwh"].to_numpy(), l0["energy_kwh"].to_numpy())),
                  f"sensor: energía igual a lineal_0 {emp}")
        comprobar(bool((s["ghi_mean"] != s["ghi_real"]).any()), f"sensor: ghi_mean difiere de ghi_real {emp}")
        pan = sim.esp.leer_panel(sim.EMPLAZAMIENTOS[emp]["sistemas"][0], "revisada")
        comprobar(np.array_equal(sim.inyectar(pan, 0.0)["energy_kwh"].to_numpy(), pan["energy_kwh"].to_numpy()),
                  f"inyectar r=0 intacta ({emp})")
        iny = sim.inyectar(pan, 0.01)
        tau_u = (pan["date"].iloc[-1] - pan["date"].min()).days / 365.25
        cociente = iny["energy_kwh"].iloc[-1] / pan["energy_kwh"].iloc[-1]
        comprobar(abs(cociente - (1 - 0.01 * tau_u)) < 1e-12, f"inyectar r=0,01 último día {cociente:.8f} vs {1-0.01*tau_u:.8f}")
    for p in sorted((salida / "ejemplos").glob("*.csv")):
        d = pd.read_csv(p, float_precision="round_trip")
        comprobar(len(d) > 0 and (d["energy_kwh"] >= 0).all() and not d[COLS_ESTIMADOR].isna().any().any(), f"ejemplo válido {p.name}")
    comprobar(len(list((salida / "ejemplos").glob("*.csv"))) == 16, "16 series de ejemplo")


if __name__ == "__main__":
    main()

