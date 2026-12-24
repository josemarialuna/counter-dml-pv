"""WP5: tasas por periodos con la irradiancia del satélite (DS1-DS5) y calibración de las ventanas en la simulación.

Uso:
    .venv/Scripts/python.exe scripts/wp5_periodos_satelite.py [--sistemas DS1 ... DS5] [--reps 200] [--salida CARPETA]
        [--partes real simulacion]

Escribe en ``revision_igpl/resultados/wp5_referencia_satelite/periodos/`` (o en ``--salida``):
  - tasas_periodos.csv                   una fila por (system, ventana, irradiancia): DML (C) y regresión (L)
  - simulacion_periodos.csv              una fila por (emplazamiento, escenario, rep, ventana): regresión sobre la ventana
  - simulacion_periodos_resumen.csv      bloques ``ventana`` y ``diferencia`` (columna ``tipo``)
  - LEEME.md

Parte 1 (datos reales): panel ``revisada`` con satélite POWER; ventanas de años naturales (extremos incluidos); cada
ventana usa su propio año normalizado, Ē y D̄. Estación: ``A_RF_RF``; satélite: RF/RF con ``FEAT_SAT``.
Parte 2 (simulación): Alice Springs, escenarios lineal_0, lineal_1 y sensor, repeticiones 0..reps-1, solo regresión.
Si falla una comprobación, se detiene y no escribe nada. Las comprobaciones contra los archivos de referencia solo se
hacen para los sistemas y repeticiones presentes en la corrida.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import base, especificacion as esp, estacionalidad as est, simulacion as sim  # noqa: E402
from soco_pv.revision.unidad_comun import tasas  # noqa: E402

warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

RES = ROOT / "revision_igpl" / "resultados"
SAT = RES / "wp5_referencia_satelite"
SALIDA_DEFECTO = SAT / "periodos"
MISMOS_ANOS = RES / "wp6_metodos" / "mismos_anos.csv"
UNIDAD_COMUN = RES / "wp4_simulacion" / "unidad_comun" / "repeticiones_unidad_comun.csv"
CONFIG = "A_RF_RF"
FEAT_SAT = ["ghi_sat", "temp_mean", "rainfall"]
VENTANAS = {"2011_2021": (2011, 2021), "2011_2016": (2011, 2016), "2013_2021": (2013, 2021),
            "2011_2017": (2011, 2017), "2016_2021": (2016, 2021)}
ESCENARIOS = ("lineal_0", "lineal_1", "sensor")
EMPLAZAMIENTO = "alice"
PARES = [("2013_2021", "2011_2016"), ("2016_2021", "2011_2016"), ("2011_2017", "2011_2021"), ("2013_2021", "2011_2021")]
COLS_TASA = ["energia_media", "d_media", "theta_C", "E0_C", "plr_C_media", "plr_C_inicial",
             "theta_L", "E0_L", "plr_L_media", "plr_L_inicial"]
TOL = 1e-9


def leer_power_diario(sitio: str) -> pd.DataFrame:
    """Irradiancia global diaria del satélite en W/m² medios (como ``wp6_mismos_anos.leer_power_diario``)."""
    p = json.load(open(SAT / f"power_diario_{sitio}.json"))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    s = pd.Series(p, dtype=float)
    s.index = pd.to_datetime(s.index, format="%Y%m%d")
    s[s < 0] = np.nan
    return pd.DataFrame({"date": s.index, "ghi_sat": s.to_numpy() * 1000.0 / 24.0})


def _ajustar(sub: pd.DataFrame, irr: str):
    if irr == "satelite":
        r = pipeline.estimar_dml(sub, features=FEAT_SAT, learner_y="rf", learner_d="rf")
        return r, tasas(r["diagnostics_df"], FEAT_SAT)
    r = base.ejecutar_configuracion(sub, CONFIG)
    return r, tasas(r["diagnostics_df"])


def _en_ventana(df: pd.DataFrame, v: str) -> pd.DataFrame:
    a, b = VENTANAS[v]
    return df[(df["year"] >= a) & (df["year"] <= b)]


# ---------------------------------------------------------------- parte 1
def parte_real(sistemas: list[str]) -> tuple[pd.DataFrame, list[str]]:
    sat = leer_power_diario(EMPLAZAMIENTO)
    filas, fallos = [], []
    for s in sistemas:
        if int(s[2:]) > 14:
            raise SystemExit(f"{s}: el script solo usa el satélite de Alice Springs (DS1-DS14)")
        ts = time.time()
        panel = esp.leer_panel(s, "revisada")
        muestra = panel.merge(sat, on="date", how="left").dropna(
            subset=pipeline.FEATURES + ["ghi_sat", "energy_kwh", "year"])
        for v in VENTANAS:
            sub = _en_ventana(muestra, v)
            anos = sorted(int(a) for a in sub["year"].unique())
            for irr in ("estacion", "satelite"):
                f = {"system": s, "ventana": v, "irradiancia": irr, "anos_lista": json.dumps(anos), "n_anos": len(anos)}
                if len(anos) < 2:
                    f.update({"dias": np.nan, "anos_span": np.nan, **{c: np.nan for c in COLS_TASA},
                              "r2_nuisance_y": np.nan, "r2_nuisance_d": np.nan,
                              "motivo": f"menos de dos años con satélite y estación en la ventana ({anos})"})
                else:
                    r, t = _ajustar(sub, irr)
                    f.update({"dias": t["dias"], "anos_span": t["anos"], **{c: t[c] for c in COLS_TASA},
                              "r2_nuisance_y": r["r2_nuisance_y"], "r2_nuisance_d": r["r2_nuisance_d"], "motivo": ""})
                filas.append(f)
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)
    df = pd.DataFrame(filas)

    ref = pd.read_csv(MISMOS_ANOS, float_precision="round_trip")
    ref = ref[ref["conjunto"] == "panel_completo"]
    dmax = 0.0
    for s in sistemas:
        for irr, irr_ref in (("estacion", "estacion_muestra_satelite"), ("satelite", "satelite")):
            nuevo = df[(df["system"] == s) & (df["ventana"] == "2011_2021") & (df["irradiancia"] == irr)].iloc[0]
            r = ref[(ref["system"] == s) & (ref["irradiancia"] == irr_ref)]
            if r.empty:
                fallos.append(f"[{s}/{irr}] sin fila de referencia en mismos_anos.csv")
                continue
            r = r.iloc[0]
            for col in ("plr_C_inicial", "plr_L_inicial", "dias"):
                a, b = float(nuevo[col]), float(r[col])
                dif = abs(a - b) / abs(b) if b else abs(a - b)
                dmax = max(dmax, dif)
                if not np.isclose(a, b, rtol=TOL, atol=0.0):
                    fallos.append(f"[{s}/{irr}] {col}: {a!r} vs mismos_anos.csv {b!r} (dif. rel. {dif:.2e})")
    print(f"Comprobación real (2011_2021 vs mismos_anos.csv): diferencia relativa máxima {dmax:.3e}", flush=True)
    return df, fallos, dmax


# ---------------------------------------------------------------- parte 2
def _pendiente(y: np.ndarray, d: np.ndarray) -> float:
    dc = d - d.mean()
    return float(np.dot(dc, y - y.mean()) / np.dot(dc, dc))


def verdades_ventana(esc: str) -> dict[str, dict[str, float]]:
    """Pérdidas verdaderas (nivel inicial) por ventana, con la serie sin ruido (como ``verdades_conjunto`` de WP4)."""
    serie = sim.simular(EMPLAZAMIENTO, esc, 0, ruido=False)
    datos = serie.dropna(subset=list(pipeline.FEATURES) + ["energy_kwh", "year"])
    out = {}
    for v in VENTANAS:
        g = _en_ventana(datos, v)
        year = g["year"].to_numpy(dtype=float)
        span = float(year.max() - year.min())
        d = (year - year.min()) / span
        res = {}
        for clave, y in (("verdad_total_inicial", g["L"].to_numpy() * g["g"].to_numpy()),
                         ("verdad_subyacente_inicial", 1.0 - sim.R_SUBYACENTE[esc] * g["tau"].to_numpy())):
            y = np.asarray(y, dtype=float)
            pend = _pendiente(y, d)
            res[clave] = float(-(pend / span) / (float(y.mean()) - pend * float(d.mean())) * 100.0) + 0.0
        out[v] = res
    return out


def parte_simulacion(reps: int) -> tuple[pd.DataFrame, pd.DataFrame, list[str], float]:
    filas = []
    for esc in ESCENARIOS:
        t0 = time.time()
        for rep in range(reps):
            serie = sim.simular(EMPLAZAMIENTO, esc, rep)
            for v in VENTANAS:
                t = est.tasa_regresion(_en_ventana(serie, v), pipeline.FEATURES)
                filas.append({"emplazamiento": EMPLAZAMIENTO, "escenario": esc, "rep": rep, "ventana": v,
                              "n_obs": t["dias"], "anos_span": t["anos"],
                              "plr_L_inicial": t["plr_L_inicial"], "plr_L_media": t["plr_L_media"]})
        print(f"[{esc}] {reps} repeticiones en {time.time() - t0:.0f} s", flush=True)
    sims = pd.DataFrame(filas)

    verdades = {esc: verdades_ventana(esc) for esc in ESCENARIOS}
    # Comprobación contra WP4 (2011_2021)
    fallos, dmax = [], 0.0
    uc = pd.read_csv(UNIDAD_COMUN, float_precision="round_trip")
    uc = uc[uc["emplazamiento"] == EMPLAZAMIENTO]
    for esc in ESCENARIOS:
        r = uc[(uc["escenario"] == esc) & (uc["rep"] < reps)].sort_values("rep")
        n = sims[(sims["escenario"] == esc) & (sims["ventana"] == "2011_2021")].sort_values("rep")
        if len(r) != len(n):
            fallos.append(f"[{esc}] repeticiones: {len(n)} vs {len(r)} en repeticiones_unidad_comun.csv")
            continue
        a, b = n["plr_L_inicial"].to_numpy(), r["plr_L_inicial"].to_numpy()
        dmax = max(dmax, float(np.max(np.abs(a - b) / np.abs(b))))
        if not np.allclose(a, b, rtol=TOL, atol=0.0):
            fallos.append(f"[{esc}] plr_L_inicial 2011_2021 no coincide con WP4 (max dif. rel. {np.max(np.abs(a-b)/np.abs(b)):.2e})")
        for clave in ("verdad_total_inicial",):
            x = verdades[esc]["2011_2021"][clave]
            for y in r[clave].unique():
                if not np.isclose(x, y, rtol=TOL, atol=1e-10):
                    fallos.append(f"[{esc}] {clave} 2011_2021: {x!r} vs WP4 {y!r}")
                dmax = max(dmax, abs(x - y) / max(abs(y), 1.0))
    print(f"Comprobación simulación (2011_2021 vs WP4): diferencia relativa máxima {dmax:.3e}", flush=True)

    def desc(x: np.ndarray) -> dict:
        q = np.percentile(x, [2.5, 50, 97.5])
        return {"media": float(x.mean()), "desv_tipica": float(x.std(ddof=1)), "p2_5": float(q[0]), "p50": float(q[1]),
                "p97_5": float(q[2])}

    res = []
    for esc in ESCENARIOS:
        g = sims[sims["escenario"] == esc]
        for v in VENTANAS:
            x = g[g["ventana"] == v].sort_values("rep")["plr_L_inicial"].to_numpy()
            vt = verdades[esc][v]
            d = desc(x)
            res.append({"tipo": "ventana", "emplazamiento": EMPLAZAMIENTO, "escenario": esc, "ventana": v,
                        "n_rep": len(x), "verdad_total_inicial": vt["verdad_total_inicial"],
                        "verdad_subyacente_inicial": vt["verdad_subyacente_inicial"], **d,
                        "sesgo_total": d["media"] - vt["verdad_total_inicial"]})
        for a, b in PARES:
            xa = g[g["ventana"] == a].sort_values("rep")["plr_L_inicial"].to_numpy()
            xb = g[g["ventana"] == b].sort_values("rep")["plr_L_inicial"].to_numpy()
            dif = xa - xb
            res.append({"tipo": "diferencia", "emplazamiento": EMPLAZAMIENTO, "escenario": esc,
                        "ventana": f"{a}_menos_{b}", "n_rep": len(dif), **desc(dif),
                        "min": float(dif.min()), "max": float(dif.max()),
                        "verdad_total_inicial": verdades[esc][a]["verdad_total_inicial"] - verdades[esc][b]["verdad_total_inicial"],
                        "verdad_subyacente_inicial": verdades[esc][a]["verdad_subyacente_inicial"]
                        - verdades[esc][b]["verdad_subyacente_inicial"]})
    return sims, pd.DataFrame(res), fallos, dmax


LEEME = """# Tasas por periodos con el satélite y calibración de las ventanas

Generado por `scripts/wp5_periodos_satelite.py` con `{orden}`.

## Archivos
- `tasas_periodos.csv`: una fila por (system, ventana, irradiancia). Sistemas: {sistemas}. Panel `revisada` unido al satélite
  POWER de Alice Springs (días con satélite y covariables presentes). Ventanas de años naturales, extremos incluidos:
  `2011_2021`, `2011_2016`, `2013_2021`, `2011_2017`, `2016_2021`. Irradiancia `estacion`: DML RF/RF (`A_RF_RF`) con las
  covariables de la estación; `satelite`: DML RF/RF con `ghi_sat`, `temp_mean`, `rainfall`. Cada ventana usa su propio año
  normalizado, Ē y D̄. Columnas: `anos_lista` (JSON), `n_anos`, `dias`, `anos_span`, `energia_media`, `d_media`, `theta_C`,
  `E0_C`, `plr_C_media`, `plr_C_inicial`, `theta_L`, `E0_L`, `plr_L_media`, `plr_L_inicial`, `r2_nuisance_y`,
  `r2_nuisance_d`, `motivo` (vacío salvo ventanas con menos de dos años). Tasas en %/año, pérdida positiva.
- `simulacion_periodos.csv`: (emplazamiento, escenario, rep, ventana, n_obs, anos_span, plr_L_inicial, plr_L_media);
  `alice`, escenarios lineal_0, lineal_1 y sensor, repeticiones 0-{ultima}; solo regresión lineal
  (`estacionalidad.tasa_regresion`).
- `simulacion_periodos_resumen.csv`: columna `tipo`. `ventana`: por (escenario, ventana) verdad total y subyacente (nivel
  inicial, serie sin ruido restringida a la ventana, como `verdades_conjunto` de WP4), media, desv_tipica (ddof=1),
  sesgo_total = media - verdad_total, p2_5, p50, p97_5 de `plr_L_inicial`. `diferencia`: `ventana` = "primera_menos_segunda";
  diferencia pareada por repetición de `plr_L_inicial` (media, desv_tipica, p2_5, p50, p97_5, min, max) y, en
  `verdad_total_inicial` / `verdad_subyacente_inicial`, la misma diferencia entre pérdidas verdaderas. Pares:
  {pares}.

## Comprobaciones (si fallan no se escribe nada)
{comprobaciones}
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sistemas", nargs="+", default=["DS1", "DS2", "DS3", "DS4", "DS5"])
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--salida", type=Path, default=SALIDA_DEFECTO)
    ap.add_argument("--partes", nargs="+", default=["real", "simulacion"], choices=["real", "simulacion"])
    a = ap.parse_args()
    orden = f"--sistemas {' '.join(a.sistemas)} --reps {a.reps} --partes {' '.join(a.partes)} --salida {a.salida}"
    print(f"Orden: wp5_periodos_satelite.py {orden}", flush=True)
    t0 = time.time()
    fallos, comp = [], []
    real = sims = resumen = None
    if "real" in a.partes:
        real, f, d = parte_real(a.sistemas)
        fallos += f
        comp.append(f"- Datos reales: en `2011_2021`, `plr_C_inicial`, `plr_L_inicial` y `dias` coinciden (rtol 1e-9) con "
                    f"`wp6_metodos/mismos_anos.csv` (panel_completo; `estacion_muestra_satelite` y `satelite`). "
                    f"Diferencia relativa máxima: {d:.3e}.")
    if "simulacion" in a.partes:
        sims, resumen, f, d = parte_simulacion(a.reps)
        fallos += f
        comp.append(f"- Simulación: en `2011_2021`, `plr_L_inicial` por repetición coincide (rtol 1e-9) con "
                    f"`wp4_simulacion/unidad_comun/repeticiones_unidad_comun.csv` y `verdad_total_inicial` (rtol 1e-9, "
                    f"atol 1e-10). Diferencia relativa máxima: {d:.3e}.")
    if fallos:
        raise SystemExit("Fallan comprobaciones; no se escribe nada:\n" + "\n".join(fallos))
    a.salida.mkdir(parents=True, exist_ok=True)
    if real is not None:
        real.to_csv(a.salida / "tasas_periodos.csv", index=False, float_format="%.17g")
    if sims is not None:
        sims.to_csv(a.salida / "simulacion_periodos.csv", index=False, float_format="%.17g")
        resumen.to_csv(a.salida / "simulacion_periodos_resumen.csv", index=False, float_format="%.17g")
    (a.salida / "LEEME.md").write_text(LEEME.format(
        orden=orden, sistemas=", ".join(a.sistemas), ultima=a.reps - 1,
        pares=", ".join(f"({x}, {y})" for x, y in PARES), comprobaciones="\n".join(comp)), encoding="utf-8")
    print(f"Escrito en {a.salida}. Todas las comprobaciones pasan. Tiempo total: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

