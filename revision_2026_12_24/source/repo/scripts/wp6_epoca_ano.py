"""WP6: sensibilidad de época del año (primer armónico anual) en los 21 sistemas reales.

Uso:
    .venv/Scripts/python.exe scripts/wp6_epoca_ano.py [--sistemas DS1 DS18 ...] [--salida CARPETA]

Escribe en ``revision_igpl/resultados/wp6_metodos/epoca_ano/`` (o en ``--salida``):
  - epoca_ano.csv          formato largo: una fila por (system, conjunto, irradiancia, variante)
  - epoca_ano_resumen.csv  una fila por sistema, todo en tasa sobre el nivel inicial
  - parciales/             un par de CSV por sistema (reanuda las corridas interrumpidas)
  - LEEME.md

Reglas: plan, «Parámetros fijados de antemano» (21 de diciembre de 2026). Especificación ``revisada``, DML RF/RF.
No se cambia ningún parámetro; las tasas base se leen de ``mismos_anos.csv`` y ``contrafactual_panel.csv``.
Si falla una comprobación no se escribe el archivo conjunto.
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
from soco_pv.revision import contrafactual_panel as cfp, especificacion as esp, estacionalidad as est  # noqa: E402
from soco_pv.revision.unidad_comun import tasas  # noqa: E402

warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

RES = ROOT / "revision_igpl" / "resultados"
WP6 = RES / "wp6_metodos"
SAT = RES / "wp5_referencia_satelite"
SALIDA = WP6 / "epoca_ano"
FEAT_SAT = ["ghi_sat", "temp_mean", "rainfall"]
MIN_DIAS_CF = 200
TOL = 1e-9
ORIGEN_MA = "revision_igpl/resultados/wp6_metodos/mismos_anos.csv"
ORIGEN_CF = "revision_igpl/resultados/wp6_metodos/contrafactual_panel.csv"
COLS = ["system", "conjunto", "irradiancia", "variante", "anos_lista", "dias", "anos_span", "energia_media", "d_media",
        "theta_L", "E0_L", "plr_L_media", "plr_L_inicial", "theta_C", "E0_C", "plr_C_media", "plr_C_inicial",
        "r2_nuisance_y", "r2_nuisance_d", "cf_media_200", "origen_base", "motivo"]


def _sitio(s: str) -> str:
    return "alice" if int(s[2:]) <= 14 else "yulara"


def leer_power_diario(sitio: str) -> pd.DataFrame:
    """Irradiancia global diaria del satélite en W/m² medios (como ``wp6_mismos_anos.leer_power_diario``)."""
    p = json.load(open(SAT / f"power_diario_{sitio}.json"))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    s = pd.Series(p, dtype=float)
    s.index = pd.to_datetime(s.index, format="%Y%m%d")
    s[s < 0] = np.nan
    return pd.DataFrame({"date": s.index, "ghi_sat": s.to_numpy() * 1000.0 / 24.0})


def _fila(s, conjunto, irr, variante, anos, motivo="", origen="reajustado") -> dict:
    f = {c: np.nan for c in COLS}
    f.update(system=s, conjunto=conjunto, irradiancia=irr, variante=variante, anos_lista=json.dumps(anos),
             origen_base=origen, motivo=motivo)
    return f


def _poner_L(f, t) -> None:
    for c in ("dias", "energia_media", "d_media", "theta_L", "E0_L", "plr_L_media", "plr_L_inicial"):
        f[c] = t[c]
    f["anos_span"] = t["anos"]


def _poner_C(f, t, r) -> None:
    _poner_L(f, t)
    for c in ("theta_C", "E0_C", "plr_C_media", "plr_C_inicial"):
        f[c] = t[c]
    f["r2_nuisance_y"], f["r2_nuisance_d"] = r["r2_nuisance_y"], r["r2_nuisance_d"]


def procesar_sistema(s, ctx) -> tuple[list[dict], list[dict]]:
    """Devuelve (filas largas, comprobaciones). Las comprobaciones son dicts con nombre, a, b, dif_rel, ok."""
    checks: list[dict] = []

    def comprobar(nombre, a, b):
        a, b = float(a), float(b)
        dif = abs(a - b) / abs(b) if b else abs(a - b)
        ok = bool(np.isclose(a, b, rtol=TOL, atol=0.0))
        checks.append({"system": s, "comprobacion": nombre, "a": a, "b": b, "dif_rel": dif, "ok": ok})
        print(f"  [{s}] {'OK ' if ok else 'FALLA'} {nombre}: dif. rel. {dif:.2e}", flush=True)

    ma = ctx["ma"]
    panel = esp.leer_panel(s, "revisada").merge(ctx["sat"][_sitio(s)], on="date", how="left")
    panel_a = est.anadir_armonicos(panel, irradiancias=("ghi_mean", "ghi_sat"))
    filas: list[dict] = []

    def fila_ma(conjunto, irr):
        q = ma[(ma["system"] == s) & (ma["conjunto"] == conjunto) & (ma["irradiancia"] == irr)]
        if len(q) != 1:
            raise SystemExit(f"[{s}] mismos_anos.csv: {len(q)} filas para {conjunto}/{irr}")
        return q.iloc[0]

    # ---- Bloque A: panel completo, irradiancia de la estación
    ref = fila_ma("panel_completo", "estacion")
    anos_a = sorted(int(y) for y in panel_a.dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"])["year"].unique())
    cf_ref = ctx["cf"].loc[s]
    # base
    tL = est.tasa_regresion(panel_a, pipeline.FEATURES)
    comprobar("A base: plr_L_inicial recalculada vs mismos_anos.csv", tL["plr_L_inicial"], ref["plr_L_inicial"])
    comprobar("A base: dias vs mismos_anos.csv", tL["dias"], ref["dias"])
    f = _fila(s, "panel_completo", "estacion", "base", anos_a, origen=f"C: {ORIGEN_MA}; cf: {ORIGEN_CF}; L: reajustado")
    _poner_L(f, tL)
    for c in ("theta_C", "E0_C", "plr_C_media", "plr_C_inicial"):
        f[c] = ref[c]
    f["cf_media_200"] = cf_ref["cf_media_200"]
    filas.append(f)
    # estacional
    feats = est.covariables(pipeline.FEATURES, "estacional")
    r = pipeline.estimar_dml(panel_a, features=feats, learner_y="rf", learner_d="rf")
    t = tasas(r["diagnostics_df"], feats)
    comprobar("A estacional: L de tasas() vs tasa_regresion", t["plr_L_inicial"],
              est.tasa_regresion(panel_a, feats)["plr_L_inicial"])
    f = _fila(s, "panel_completo", "estacion", "estacional", anos_a)
    _poner_C(f, t, r)
    dias_a = cfp.dias_por_anio(panel_a, feats)
    anos_cf = sorted(y for y, n in dias_a.items() if n >= MIN_DIAS_CF)
    if len(anos_cf) >= 2:
        pred = cfp.predicciones_cruzadas(panel_a, feats, min_dias=MIN_DIAS_CF, n_jobs=1)
        f["cf_media_200"] = cfp.tasa_contrafactual(pred, anos_cf, "media")["tasa"]
    else:
        f["motivo"] = f"contrafactual: menos de dos años con al menos {MIN_DIAS_CF} días: {anos_cf}"
    filas.append(f)
    # interacción
    f = _fila(s, "panel_completo", "estacion", "interaccion", anos_a)
    _poner_L(f, est.tasa_regresion(panel_a, est.covariables(pipeline.FEATURES, "interaccion", "ghi_mean")))
    filas.append(f)

    # ---- Bloque B: muestra con las dos irradiancias
    muestra = panel_a.dropna(subset=pipeline.FEATURES + ["ghi_sat", "energy_kwh", "year"])
    cache: dict[tuple, tuple] = {}  # (años, irradiancia) -> (r, t) de la variante estacional
    cache_int: dict[tuple, dict] = {}
    for conjunto in ("panel_completo", "rdtools_poa55"):
        refs = {irr: fila_ma(conjunto, irr) for irr in ("estacion_muestra_satelite", "satelite")}
        for irr, base_feats, col_irr in (("estacion_muestra_satelite", pipeline.FEATURES, "ghi_mean"),
                                         ("satelite", FEAT_SAT, "ghi_sat")):
            rf = refs[irr]
            anos = [int(a) for a in json.loads(rf["anos_lista"])] if isinstance(rf["anos_lista"], str) else []
            if not anos or pd.isna(rf["plr_C_inicial"]):
                motivo = rf["motivo"] if isinstance(rf["motivo"], str) and rf["motivo"] else "fila vacía en mismos_anos.csv"
                for v in est.VARIANTES:
                    filas.append(_fila(s, conjunto, irr, v, anos, motivo=motivo, origen=ORIGEN_MA))
                continue
            sub = muestra[muestra["year"].isin(anos)]
            # base
            tb = est.tasa_regresion(sub, base_feats)
            comprobar(f"B {conjunto}/{irr} base: plr_L_inicial recalculada vs mismos_anos.csv",
                      tb["plr_L_inicial"], rf["plr_L_inicial"])
            comprobar(f"B {conjunto}/{irr} base: dias vs mismos_anos.csv", tb["dias"], rf["dias"])
            f = _fila(s, conjunto, irr, "base", anos, origen=ORIGEN_MA)
            for c in ("dias", "anos_span", "energia_media", "d_media", "theta_L", "E0_L", "plr_L_media", "plr_L_inicial",
                      "theta_C", "E0_C", "plr_C_media", "plr_C_inicial"):
                f[c] = rf[c]
            filas.append(f)
            # estacional (se reutiliza si los años coinciden)
            feats_e = est.covariables(base_feats, "estacional")
            clave = (tuple(anos), irr)
            nuevo = clave not in cache
            if nuevo:
                r = pipeline.estimar_dml(sub, features=feats_e, learner_y="rf", learner_d="rf")
                t = tasas(r["diagnostics_df"], feats_e)
                comprobar(f"B {conjunto}/{irr} estacional: L de tasas() vs tasa_regresion", t["plr_L_inicial"],
                          est.tasa_regresion(sub, feats_e)["plr_L_inicial"])
                cache[clave] = (r, t)
            r, t = cache[clave]
            f = _fila(s, conjunto, irr, "estacional", anos,
                      origen="reajustado" if nuevo else "reutilizado (mismos años)")
            _poner_C(f, t, r)
            filas.append(f)
            # interacción
            if clave not in cache_int:
                cache_int[clave] = est.tasa_regresion(sub, est.covariables(base_feats, "interaccion", col_irr))
                orig = "reajustado"
            else:
                orig = "reutilizado (mismos años)"
            f = _fila(s, conjunto, irr, "interaccion", anos, origen=orig)
            _poner_L(f, cache_int[clave])
            filas.append(f)
    return filas, checks


def resumen_sistema(s, filas, conj) -> dict:
    def v(conjunto, irr, variante, col):
        return next(f for f in filas if f["conjunto"] == conjunto and f["irradiancia"] == irr and f["variante"] == variante)[col]

    out = {"system": s}
    a = ("panel_completo", "estacion")
    out.update(
        L_base=v(*a, "base", "plr_L_inicial"), L_estacional=v(*a, "estacional", "plr_L_inicial"),
        L_interaccion=v(*a, "interaccion", "plr_L_inicial"),
        C_base=v(*a, "base", "plr_C_inicial"), C_estacional=v(*a, "estacional", "plr_C_inicial"),
        CF_base=v(*a, "base", "cf_media_200"), CF_estacional=v(*a, "estacional", "cf_media_200"),
        r2_y_base=np.nan, r2_y_estacional=v(*a, "estacional", "r2_nuisance_y"))
    pc, sat, ems = "panel_completo", "satelite", "estacion_muestra_satelite"
    out.update(
        C_sat_base=v(pc, sat, "base", "plr_C_inicial"), C_sat_estacional=v(pc, sat, "estacional", "plr_C_inicial"),
        L_sat_base=v(pc, sat, "base", "plr_L_inicial"), L_sat_estacional=v(pc, sat, "estacional", "plr_L_inicial"),
        L_sat_interaccion=v(pc, sat, "interaccion", "plr_L_inicial"),
        C_estmuestra_estacional=v(pc, ems, "estacional", "plr_C_inicial"),
        rdtools_poa55=conj.loc[s, "rd_poa55_tasa"])
    rd = "rdtools_poa55"
    out.update(
        C_est_rd_base=v(rd, ems, "base", "plr_C_inicial"), C_est_rd_estacional=v(rd, ems, "estacional", "plr_C_inicial"),
        C_sat_rd_base=v(rd, sat, "base", "plr_C_inicial"), C_sat_rd_estacional=v(rd, sat, "estacional", "plr_C_inicial"),
        L_sat_rd_base=v(rd, sat, "base", "plr_L_inicial"), L_sat_rd_estacional=v(rd, sat, "estacional", "plr_L_inicial"))
    return out


LEEME = """# Época del año en los 21 sistemas (WP6)

Generado por `scripts/wp6_epoca_ano.py` (argumentos: `--sistemas` opcional, `--salida` opcional; por defecto los 21 sistemas
y esta carpeta). Reglas: plan, «Parámetros fijados de antemano» (21-12-2026). Especificación `revisada`, DML RF/RF, semillas
de `pipeline` y `contrafactual_panel` sin cambios. Sin cambios en `pipeline.py`. Las corridas por sistema se guardan en
`parciales/` y se reanudan.

Variantes (`src/soco_pv/revision/estacionalidad.py`): `base`, `estacional` (seno y coseno de 2π·día/365,25),
`interaccion` (además irradiancia × seno y × coseno; solo regresión lineal).

## Archivos
- `epoca_ano.csv`: una fila por (system, conjunto, irradiancia, variante). Columnas: `anos_lista` (JSON), `dias`, `anos_span`,
  `energia_media`, `d_media`, `theta_L`, `E0_L`, `plr_L_media`, `plr_L_inicial`, `theta_C`, `E0_C`, `plr_C_media`,
  `plr_C_inicial`, `r2_nuisance_y`, `r2_nuisance_d`, `cf_media_200` (contrafactual de media diaria, años con >= 200 días),
  `origen_base`, `motivo`. Las tasas `*_inicial` están en %/año sobre el nivel inicial (pérdida positiva). Celdas que no
  aplican, vacías. Todos los decimales (`%.17g`).
  - Bloque A: conjunto `panel_completo`, irradiancia `estacion`. En `base`, C y `cf_media_200` se leen de `mismos_anos.csv`
    y `contrafactual_panel.csv`; L se recalcula.
  - Bloque B: conjuntos `panel_completo` y `rdtools_poa55` sobre la muestra con las dos irradiancias; irradiancias
    `estacion_muestra_satelite` (covariables de la estación) y `satelite` (`ghi_sat`, `temp_mean`, `rainfall`). En `base`,
    C y L se leen de `mismos_anos.csv`. Si los años de ambos conjuntos coinciden se reutiliza el ajuste.
- `epoca_ano_resumen.csv`: una fila por sistema, en tasa sobre el nivel inicial. `r2_y_base` queda vacía (`mismos_anos.csv`
  no lo guarda). `C_est_rd_*` son la irradiancia `estacion_muestra_satelite` en los años de RdTools.
- `comprobaciones.csv`: cada comprobación con su diferencia relativa.

## Comprobaciones (rtol 1e-9; si falla alguna no se escribe el archivo conjunto)
- A base: `plr_L_inicial` recalculada y `dias` frente a `mismos_anos.csv`.
- A estacional: L de `unidad_comun.tasas` frente a `tasa_regresion` con las mismas covariables.
- B base: `plr_L_inicial` recalculada y `dias` frente a `mismos_anos.csv`, por conjunto e irradiancia.
- B estacional: igual que A estacional.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args()
    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    print(f"Orden: wp6_epoca_ano.py --sistemas {' '.join(sistemas)} --salida {args.salida}", flush=True)
    t0 = time.time()
    rd_ = lambda p: pd.read_csv(p, float_precision="round_trip")  # noqa: E731
    ctx = {
        "ma": rd_(WP6 / "mismos_anos.csv"),
        "cf": rd_(WP6 / "contrafactual_panel.csv").set_index("system"),
        "conj": rd_(WP6 / "comparacion_conjunta.csv").set_index("system"),
        "sat": {sitio: leer_power_diario(sitio) for sitio in ("alice", "yulara")},
    }
    par = args.salida / "parciales"
    par.mkdir(parents=True, exist_ok=True)
    largas, resumenes, checks = [], [], []
    for s in sistemas:
        pf, pc = par / f"{s}_largo.csv", par / f"{s}_comprobaciones.csv"
        if pf.exists() and pc.exists():
            print(f"[{s}] reanudado desde parciales", flush=True)
            d = pd.read_csv(pf, float_precision="round_trip")
            filas = d[COLS].to_dict("records")
            c = pd.read_csv(pc, float_precision="round_trip").to_dict("records")
        else:
            ts = time.time()
            filas, c = procesar_sistema(s, ctx)
            if all(x["ok"] for x in c):
                pd.DataFrame(filas)[COLS].to_csv(pf, index=False, float_format="%.17g")
                pd.DataFrame(c).to_csv(pc, index=False, float_format="%.17g")
            print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)
        checks.extend(c)
        if not all(bool(x["ok"]) for x in c):
            raise SystemExit(f"Falla una comprobación en {s}; no se escribe el archivo conjunto.")
        largas.extend(filas)
        resumenes.append(resumen_sistema(s, filas, ctx["conj"]))
    args.salida.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(largas)[COLS].to_csv(args.salida / "epoca_ano.csv", index=False, float_format="%.17g")
    pd.DataFrame(resumenes).to_csv(args.salida / "epoca_ano_resumen.csv", index=False, float_format="%.17g")
    pd.DataFrame(checks).to_csv(args.salida / "comprobaciones.csv", index=False, float_format="%.17g")
    (args.salida / "LEEME.md").write_text(LEEME, encoding="utf-8")
    dif = pd.DataFrame(checks)["dif_rel"].max()
    print(f"Escritos 4 archivos en {args.salida} ({len(sistemas)} sistemas). Dif. rel. máxima: {dif:.2e}. "
          f"Tiempo total: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

