"""WP6: tabla con todas las tasas sobre el nivel inicial ajustado (unidad común), DML (C) y regresión lineal (L).

Uso:
    .venv/Scripts/python.exe scripts/wp6_tabla_unidad_comun.py [--sistemas DS1 ...]

Escribe ``revision_igpl/resultados/wp6_metodos/tabla_unidad_comun.csv`` (revisada, A_RF_RF). Reajusta DML sobre el panel
de días de producción completa (como la variante ``cobertura_produccion`` de ``wp5_diagnostico_alarmas.py``). Semillas,
árboles y pliegues: los de ``pipeline`` (sin cambios). Si falla una comprobación, se detiene.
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

RES = ROOT / "revision_igpl" / "resultados"
SALIDA = RES / "wp6_metodos" / "tabla_unidad_comun.csv"
TOL = 1e-9
COLS_CF_RD = ["cf_tasa", "cf_anos", "rd_poa55_tasa", "rd_poa55_ic_inf", "rd_poa55_ic_sup", "rd_poa55_anos"]


def tasas(diag: pd.DataFrame) -> dict:
    """Estimadores C y L sobre una tabla con energy_kwh, D_normalized, covariables, Y_tilde, D_tilde, year."""
    Y = diag["energy_kwh"].to_numpy(dtype=float)
    D = diag["D_normalized"].to_numpy(dtype=float)
    Yt = diag["Y_tilde"].to_numpy(dtype=float)
    Dt = diag["D_tilde"].to_numpy(dtype=float)
    anos = float(diag["year"].max() - diag["year"].min())
    media, dmedia = float(Y.mean()), float(D.mean())
    X = np.column_stack([np.ones(len(Y)), D, diag[pipeline.FEATURES].to_numpy(dtype=float)])
    th = {"C": float(np.dot(Dt, Yt) / np.dot(Dt, Dt)), "L": float(np.linalg.lstsq(X, Y, rcond=None)[0][1])}
    out = {"anos": anos, "dias": int(len(Y)), "energia_media": media, "d_media": dmedia}
    for k, t in th.items():
        e0 = media - t * dmedia
        out[f"theta_{k}"] = t
        out[f"E0_{k}"] = e0
        out[f"plr_{k}_media"] = float(pipeline.theta_to_plr(t, media, anos))
        out[f"plr_{k}_inicial"] = -(t / anos) / e0 * 100.0
    return out


def sufijar(d: dict, suf: str) -> dict:
    nombres = {"anos": "anos", "dias": "dias", "energia_media": "energia_media", "d_media": "d_media"}
    res = {}
    for k, v in d.items():
        if k in nombres:
            res[f"{k}_{suf}"] = v
        elif k.startswith("theta_") or k.startswith("E0_"):
            res[f"{k}_{suf}"] = v
        else:  # plr_X_media / plr_X_inicial
            res[f"{k}_{suf}"] = v
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    args = ap.parse_args()
    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    print(f"Orden: wp6_tabla_unidad_comun.py --sistemas {' '.join(sistemas)}", flush=True)
    t0 = time.time()

    den = pd.read_csv(RES / "wp2_robustez" / "denominador.csv", float_precision="round_trip")
    den = den[(den.especificacion == "revisada") & (den.config == "A_RF_RF")].set_index("system")
    estc = pd.read_csv(RES / "wp2_robustez" / "estimadores.csv", float_precision="round_trip")
    estc = estc[(estc.especificacion == "revisada") & (estc.config == "A_RF_RF")].set_index("system")
    w5 = pd.read_csv(RES / "wp5_diagnostico" / "tasa_dias_completos_por_sistema.csv", float_precision="round_trip").set_index("system")
    conj = pd.read_csv(RES / "wp6_metodos" / "comparacion_conjunta.csv").set_index("system")

    def cerca(a, b):
        return bool(np.isclose(a, b, rtol=TOL, atol=0.0))

    filas, fallos = [], []
    for s in sistemas:
        ts = time.time()
        pred = esp.leer_predicciones(s, "revisada", "A_RF_RF")
        todos = tasas(pred)
        fila = {"system": s, "especificacion": "revisada", "config": "A_RF_RF"}
        fila.update(sufijar(todos, "todos"))
        hechos = {
            "plr_C_media_todos vs denominador.plr_media_ventana": (todos["plr_C_media"], den.loc[s, "plr_media_ventana"]),
            "plr_C_inicial_todos vs denominador.plr_nivel_inicial_ajustado": (todos["plr_C_inicial"], den.loc[s, "plr_nivel_inicial_ajustado"]),
            "plr_L_media_todos vs estimadores.plr_L": (todos["plr_L_media"], estc.loc[s, "plr_L"]),
        }

        # Días de producción completa (misma restricción que wp5, variante cobertura_produccion)
        ind = esp.leer_indicadores(s)
        panel = esp.leer_panel(s, "revisada")
        p = dg.quitar_anios_cortos(dg.restringir_dias_completos(panel, ind, True))
        motivo = ""
        comp = None
        if p["year"].nunique() < dg.MIN_ANIOS:
            motivo = f"quedan {p['year'].nunique()} años con >= {dg.MIN_DIAS_ANIO} días (< {dg.MIN_ANIOS})"
        else:
            try:
                r = base.ejecutar_configuracion(p.reset_index(drop=True), "A_RF_RF")
                comp = tasas(r["diagnostics_df"])
                hechos["plr_C_media_completos vs wp5.plr_cobertura_produccion"] = (comp["plr_C_media"], w5.loc[s, "plr_cobertura_produccion"])
                hechos["plr_C_media_completos vs resultado del ajuste (plr_pct)"] = (comp["plr_C_media"], r["plr_pct"])
            except Exception as e:  # se registra y lo revisa la sesión principal
                motivo = f"{type(e).__name__}: {e}"
        if comp is not None:
            fila.update(sufijar(comp, "completos"))
        else:
            for k in tasas(pred):
                fila[f"{k}_completos"] = np.nan
            if not pd.isna(w5.loc[s, "plr_cobertura_produccion"]):
                fallos.append(f"[{s}] sin estimación nueva pero wp5 tiene tasa: {motivo}")
        fila["motivo_completos"] = motivo
        fila["componente_disponibilidad_inicial"] = (
            todos["plr_C_inicial"] - comp["plr_C_inicial"] if comp is not None else np.nan
        )
        for c in COLS_CF_RD:
            fila[c] = conj.loc[s, c]

        # Conversión exacta plr_inicial = plr_media / (1 + plr_media*anos*Dmedia/100)
        for nombre, d in (("todos", todos), ("completos", comp)):
            if d is None:
                continue
            for k in ("C", "L"):
                m = d[f"plr_{k}_media"]
                esperado = m / (1.0 + m * d["anos"] * d["d_media"] / 100.0)
                hechos[f"conversion {k} {nombre}"] = (d[f"plr_{k}_inicial"], esperado)

        for nom, (a, b) in hechos.items():
            ok = cerca(a, b)
            print(f"  [{s}] {'OK ' if ok else 'FALLA'} {nom}: {a!r} vs {b!r}", flush=True)
            if not ok:
                fallos.append(f"[{s}] {nom}: {a!r} vs {b!r}")
        filas.append(fila)
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)

        if fallos:
            break

    df = pd.DataFrame(filas)
    if fallos:
        raise SystemExit("Fallan comprobaciones; no se escribe la tabla:\n" + "\n".join(fallos))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA, index=False, float_format="%.17g")
    print(f"Escrito {SALIDA} ({len(df)} filas). Todas las comprobaciones pasan. Tiempo total: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

