"""WP4: tasas de la simulación convertidas a la unidad común (pérdida relativa al nivel inicial).

Uso:
    .venv/Scripts/python.exe scripts/wp4_simulacion_unidad_comun.py [--corridas CARPETA] [--salida CARPETA]

No reajusta nada: convierte las repeticiones ya guardadas en ``corridas/repeticiones__*.csv``. Las tasas guardadas
(``plr_A``, ``plr_L``, ``plr_B_*``, ``plr_C_*``) y las pérdidas verdaderas están en la unidad «sobre la energía media»
(``pipeline.theta_to_plr(theta, media, span)``: A, L, B y C usan la misma media y el mismo span; se comprueba en el código
de ``estimadores_simples``). Conversión exacta, con ``anos`` = ``year_span`` y ``dbar`` = media de ``D_normalized``
del panel sobre el que se estima:

    r_inicial = r_media / (1 + r_media * anos * dbar / 100)

Comprobaciones: (1) ``n`` de la serie sin ruido igual a ``n_obs`` de todas las filas y 200 repeticiones (0-199);
(2) la misma lógica de resumen aplicada a las tasas sin convertir reproduce ``corridas/resumen_estimadores.csv``
(rtol 1e-9).

No se convierten los intervalos: la conversión es creciente y se aplica igual a la pérdida verdadera, así que la
cobertura no cambia.

Escribe en ``unidad_comun/``: ``repeticiones_unidad_comun.csv`` y ``resumen_estimadores_unidad_comun.csv``.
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
sys.path.insert(0, str(Path(__file__).resolve().parent))

from soco_pv.revision import simulacion as sim  # noqa: E402
from soco_pv.revision import simulacion_estimadores as se  # noqa: E402

BASE = ROOT / "revision_igpl" / "resultados" / "wp4_simulacion"
CORRIDAS = BASE / "corridas"
SALIDA = BASE / "unidad_comun"
UMBRALES = (5, 3, 7)
N_REPS = 200
TASAS = [f"plr_{e}" for e in se.ESTIMADORES]


def a_unidad_inicial(r_media, anos: float, dbar: float):
    """Conversión exacta de «sobre la energía media» a «sobre el nivel inicial»."""
    r = np.asarray(r_media, dtype=float)
    return r / (1.0 + r * anos * dbar / 100.0)


def resumen(df: pd.DataFrame, sufijo: str, extra: bool) -> pd.DataFrame:
    """Misma lógica que ``resumen_estimadores`` de ``wp4_simulacion.py``; ``sufijo`` = '' o '_inicial'."""
    filas = []
    for (emp, esc), g in df.groupby(["emplazamiento", "escenario"], sort=False):
        vt, vs = float(g[f"verdad_total{sufijo}"].iloc[0]), float(g[f"verdad_subyacente{sufijo}"].iloc[0])
        for e in se.ESTIMADORES:
            x = g[f"plr_{e}{sufijo}"].to_numpy(dtype=float)
            fila = {
                "emplazamiento": emp, "escenario": esc, "estimador": e, "n_rep": int(len(x)),
                "verdad_total": vt, "verdad_subyacente": vs,
                "media": float(x.mean()), "desv_tipica": float(x.std(ddof=1)) if len(x) > 1 else np.nan,
                "sesgo_total": float(x.mean() - vt), "rmse_total": float(np.sqrt(np.mean((x - vt) ** 2))),
                "sesgo_subyacente": float(x.mean() - vs), "rmse_subyacente": float(np.sqrt(np.mean((x - vs) ** 2))),
            }
            for u in UMBRALES:
                fila[f"frac_mayor_{u}"] = float(np.mean(x > u))
            if extra:
                fila["media_unidad_enviada"] = float(g[f"plr_{e}"].to_numpy(dtype=float).mean())
                fila["verdad_total_unidad_enviada"] = float(g["verdad_total"].iloc[0])
            filas.append(fila)
    return pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corridas", type=Path, default=CORRIDAS)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    filas = []
    for emp in sim.EMPLAZAMIENTOS:
        for esc in sim.ESCENARIOS:
            ruta = a.corridas / f"repeticiones__{emp}__{esc}.csv"
            r = pd.read_csv(ruta)
            serie = sim.simular(emp, esc, 0, ruido=False)
            p = se.preparar(serie)
            anos, dbar, n = p["year_span"], float(p["d"].mean()), len(p["y"])
            if not (r["n_obs"] == n).all():
                sys.exit(f"[{emp}/{esc}] n={n} distinto de n_obs de las repeticiones: {sorted(r['n_obs'].unique())}")
            if sorted(r["rep"].astype(int).tolist()) != list(range(N_REPS)):
                sys.exit(f"[{emp}/{esc}] las repeticiones no son exactamente 0-{N_REPS - 1} ({len(r)} filas)")
            out = pd.DataFrame({"emplazamiento": emp, "escenario": esc, "rep": r["rep"].astype(int),
                                "n_obs": r["n_obs"], "anos": anos, "dbar": dbar})
            for nom in ("verdad_total", "verdad_subyacente", *TASAS):
                out[f"{nom}_inicial"] = a_unidad_inicial(r[nom].to_numpy(dtype=float), anos, dbar)
                out[nom] = r[nom].to_numpy(dtype=float)  # auxiliar para el resumen
            filas.append(out)
    todo = pd.concat(filas, ignore_index=True)
    print(f"Comprobación 1 (n_obs y 200 repeticiones): correcta en {len(filas)} combinaciones", flush=True)

    # Comprobación 2: la lógica de resumen sin convertir reproduce el resumen enviado
    ref = pd.read_csv(a.corridas / "resumen_estimadores.csv")
    nuevo = resumen(todo, "", extra=False)
    claves = ["emplazamiento", "escenario", "estimador"]
    m = ref.merge(nuevo, on=claves, suffixes=("_ref", "_nuevo"))
    if len(m) != len(ref) or len(m) != len(nuevo):
        sys.exit(f"Comprobación 2: el número de filas no coincide ({len(ref)}, {len(nuevo)}, {len(m)})")
    dmax = 0.0
    for c in ref.columns:
        if c in claves:
            continue
        x, y = m[f"{c}_ref"].to_numpy(dtype=float), m[f"{c}_nuevo"].to_numpy(dtype=float)
        if not np.allclose(x, y, rtol=1e-9, atol=0.0, equal_nan=True):
            sys.exit(f"Comprobación 2 fallida en la columna {c}")
        with np.errstate(divide="ignore", invalid="ignore"):
            rel = np.where(x == y, 0.0, np.abs(x - y) / np.abs(x))
        dmax = max(dmax, float(np.nanmax(rel)))
    print(f"Comprobación 2 (resumen sin convertir = resumen enviado): diferencia relativa máxima {dmax:.3e}", flush=True)

    cols = ["emplazamiento", "escenario", "rep", "n_obs", "anos", "dbar", "verdad_total_inicial",
            "verdad_subyacente_inicial", *[f"{t}_inicial" for t in TASAS]]
    todo[cols].to_csv(a.salida / "repeticiones_unidad_comun.csv", index=False, float_format="%.17g")
    res = resumen(todo, "_inicial", extra=True)
    res.to_csv(a.salida / "resumen_estimadores_unidad_comun.csv", index=False, float_format="%.17g")
    print(f"Escritas {len(todo)} repeticiones y {len(res)} filas de resumen en {a.salida}", flush=True)


if __name__ == "__main__":
    main()

