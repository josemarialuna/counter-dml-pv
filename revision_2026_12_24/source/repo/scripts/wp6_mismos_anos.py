"""WP6: DML (C), regresión lineal (L) y contrafactual sobre los mismos días y años, en las dos unidades de tasa.

Uso:
    .venv/Scripts/python.exe scripts/wp6_mismos_anos.py [--sistemas DS1 DS18 ...] [--salida CARPETA]

Escribe en ``revision_igpl/resultados/wp6_metodos/`` (o en ``--salida``):
  - mismos_anos.csv            una fila por (system, conjunto de años, irradiancia)
  - contrafactual_panel.csv    una fila por sistema: contrafactual del congreso aplicado al panel revisado
  - mismos_anos_resumen.csv    una fila por sistema, todo en tasa sobre el nivel inicial (%/año, pérdida positiva)

Especificación ``revisada``, DML RF/RF (``A_RF_RF``). Cada subpanel usa su propio D_normalized, Ē, D̄ y años. Semillas,
árboles y pliegues: los de ``pipeline`` y ``contrafactual_panel`` (sin cambios). Si falla una comprobación, se detiene y
no escribe nada. Con ``--sistemas`` y sin ``--salida`` escribe también en la carpeta por defecto: usar ``--salida`` en
las pruebas.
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
from soco_pv.revision import base, contrafactual_panel as cfp, especificacion as esp  # noqa: E402
from soco_pv.revision.unidad_comun import tasas  # noqa: E402

warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

RES = ROOT / "revision_igpl" / "resultados"
WP6 = RES / "wp6_metodos"
CARPETAS = [WP6 / "alice_springs_2011_2021", WP6 / "yulara_2016_2021"]
SAT = RES / "wp5_referencia_satelite"
CONFIG = "A_RF_RF"
CASO_RD = "poa55"
FEAT_SAT = ["ghi_sat", "temp_mean", "rainfall"]
MIN_DIAS_CF = 300
MIN_DIAS_CF_PANEL = 200
TOL = 1e-9
CONJUNTOS = ["panel_completo", "cf_congreso", "cf_panel_300", "rdtools_poa55"]
CON_SATELITE = ["panel_completo", "rdtools_poa55"]
COLS_TASA = [
    "energia_media", "d_media", "theta_C", "E0_C", "plr_C_media", "plr_C_inicial",
    "theta_L", "E0_L", "plr_L_media", "plr_L_inicial",
]


def _lista_anos(texto) -> list[int]:
    if not isinstance(texto, str) or not texto:
        return []
    return sorted(int(a) for a in json.loads(texto))


def _abrev(anos: list[int]) -> str:
    return f"{min(anos)}-{max(anos)} ({len(anos)})" if anos else ""


def _anos_panel(panel: pd.DataFrame) -> list[int]:
    """Años con al menos un día completo en las variables del modelo."""
    validos = panel.dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"])
    return sorted(int(a) for a in validos["year"].unique())


def _sitio(s: str) -> str:
    return "alice" if int(s[2:]) <= 14 else "yulara"


def leer_power_diario(sitio: str) -> pd.DataFrame:
    """Irradiancia global diaria del satélite en W/m² medios (como ``wp5_referencia_satelite.leer_power_diario``)."""
    p = json.load(open(SAT / f"power_diario_{sitio}.json"))["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"]
    s = pd.Series(p, dtype=float)
    s.index = pd.to_datetime(s.index, format="%Y%m%d")
    s[s < 0] = np.nan
    return pd.DataFrame({"date": s.index, "ghi_sat": s.to_numpy() * 1000.0 / 24.0})


def _fila_vacia(s, conjunto, irr, anos, motivo) -> dict:
    f = {"system": s, "conjunto": conjunto, "irradiancia": irr, "anos_lista": json.dumps(anos), "anos": _abrev(anos),
         "n_anos": len(anos), "dias": np.nan, "anos_span": np.nan}
    f.update({c: np.nan for c in COLS_TASA})
    f.update(reajustado=False, motivo=motivo)
    return f


def _fila(s, conjunto, irr, diag, t, reajustado) -> dict:
    anos = sorted(int(a) for a in diag["year"].unique())
    f = {"system": s, "conjunto": conjunto, "irradiancia": irr, "anos_lista": json.dumps(anos), "anos": _abrev(anos),
         "n_anos": len(anos), "dias": t["dias"], "anos_span": t["anos"]}
    f.update({c: t[c] for c in COLS_TASA})
    f.update(reajustado=bool(reajustado), motivo="")
    return f


def _ajustar(sub: pd.DataFrame, irr: str):
    """Devuelve (resultado, diag, tasas). ``estacion*``: covariables de la estación; ``satelite``: ghi_sat."""
    if irr == "satelite":
        r = pipeline.estimar_dml(sub, features=FEAT_SAT, learner_y="rf", learner_d="rf")
        return r, r["diagnostics_df"], tasas(r["diagnostics_df"], FEAT_SAT)
    r = base.ejecutar_configuracion(sub, CONFIG)
    return r, r["diagnostics_df"], tasas(r["diagnostics_df"])


def procesar_sistema(s, ctx) -> tuple[list[dict], dict, list[str]]:
    """Filas largas, fila de contrafactual y lista de fallos para un sistema."""
    conj, res_guardados, tuc, wp5sat, cf_c, rd_c = (ctx[k] for k in ("conj", "res", "tuc", "wp5sat", "cf", "rd"))
    fallos: list[str] = []
    panel = esp.leer_panel(s, "revisada")
    anos_p = _anos_panel(panel)
    did = conj.loc[s, "dataset_id"]
    dias = cfp.dias_por_anio(panel)

    # Años de cada conjunto
    otros: dict[str, tuple[list[int], str]] = {"panel_completo": (anos_p, "")}
    c = cf_c[cf_c["dataset_id"] == did]
    if c.empty:
        otros["cf_congreso"] = ([], "sin fila en counterfactual_summary.csv")
    else:
        a = _lista_anos(c.iloc[0]["valid_years"])
        otros["cf_congreso"] = (a, "" if a else "el contrafactual del congreso no tiene años válidos")
    a = sorted(y for y, n in dias.items() if n >= MIN_DIAS_CF)
    otros["cf_panel_300"] = (a, "" if a else f"ningún año con al menos {MIN_DIAS_CF} días")
    q = rd_c[(rd_c["dataset_id"] == did) & (rd_c["rdtools_case"] == CASO_RD)]
    if q.empty:
        otros["rdtools_poa55"] = ([], "sin fila en rdtools_summary.csv")
    elif q.iloc[0]["status"] != "ok":
        otros["rdtools_poa55"] = ([], f"RdTools {CASO_RD} con status {q.iloc[0]['status']}")
    else:
        a = _lista_anos(q.iloc[0]["selected_years"])
        otros["rdtools_poa55"] = (a, "" if a else "RdTools no tiene años seleccionados")

    filas: list[dict] = []
    cache_est: dict[tuple, tuple] = {}
    cache_sat: dict[tuple, tuple] = {}
    cache_ems: dict[tuple, tuple] = {}
    inters: dict[str, list[int]] = {}

    # Estación sobre el panel revisado
    for nombre in CONJUNTOS:
        anos_otro, motivo = otros[nombre]
        inter = sorted(set(anos_p) & set(anos_otro))
        inters[nombre] = inter
        if not anos_otro:
            filas.append(_fila_vacia(s, nombre, "estacion", [], motivo))
            continue
        if len(inter) < 2:
            filas.append(_fila_vacia(
                s, nombre, "estacion", inter,
                f"menos de dos años en común entre el panel revisado {anos_p} y {nombre} {anos_otro}"))
            continue
        clave = tuple(inter)
        reaj = False
        if nombre == "panel_completo" or inter == anos_p:
            if tuple(anos_p) not in cache_est:
                cache_est[tuple(anos_p)] = _ajustar(panel, "estacion")
        elif clave not in cache_est:
            cache_est[clave] = _ajustar(panel[panel["year"].isin(inter)], "estacion")
            reaj = True
        _, diag, t = cache_est[tuple(anos_p) if (nombre == "panel_completo" or inter == anos_p) else clave]
        filas.append(_fila(s, nombre, "estacion", diag, t, reaj))

    # Satélite (y estación sobre la misma muestra)
    muestra = panel.merge(ctx["sat"][_sitio(s)], on="date", how="left").dropna(
        subset=pipeline.FEATURES + ["ghi_sat", "energy_kwh", "year"])
    for nombre in CON_SATELITE:
        inter = inters[nombre]
        anos_otro, motivo = otros[nombre]
        if not anos_otro or len(inter) < 2:
            m = motivo or f"menos de dos años en común entre el panel revisado {anos_p} y {nombre} {anos_otro}"
            filas.append(_fila_vacia(s, nombre, "satelite", inter, m))
            filas.append(_fila_vacia(s, nombre, "estacion_muestra_satelite", inter, m))
            continue
        sub = muestra[muestra["year"].isin(inter)]
        if sub["year"].nunique() < 2:
            m = f"menos de dos años con satélite y estación presentes ({sorted(sub['year'].unique().tolist())})"
            filas.append(_fila_vacia(s, nombre, "satelite", inter, m))
            filas.append(_fila_vacia(s, nombre, "estacion_muestra_satelite", inter, m))
            continue
        clave = tuple(sorted(int(y) for y in sub["year"].unique()))
        for irr, cache in (("satelite", cache_sat), ("estacion_muestra_satelite", cache_ems)):
            reaj = False
            if clave not in cache:
                cache[clave] = _ajustar(sub, "satelite" if irr == "satelite" else "estacion")
                reaj = True
            r, diag, t = cache[clave]
            filas.append(_fila(s, nombre, irr, diag, t, reaj))
            if nombre == "panel_completo" and irr == "satelite":
                ref = wp5sat.loc[s]
                filas[-1]["_n_obs"] = r["n_obs"]
                filas[-1]["_ref_n_obs"] = ref["n_obs"]
                filas[-1]["_ref_plr"] = ref["plr_satelite"]

    # Contrafactual sobre el panel revisado (una sola vez)
    pred = cfp.predicciones_cruzadas(panel, min_dias=MIN_DIAS_CF_PANEL, n_jobs=1)
    anos_300 = sorted(y for y, n in dias.items() if n >= MIN_DIAS_CF)
    anos_200 = sorted(y for y, n in dias.items() if n >= MIN_DIAS_CF_PANEL)
    cf = {"system": s, "dias_por_anio": json.dumps({str(k): v for k, v in sorted(dias.items())}),
          "anos_300": json.dumps(anos_300), "anos_200": json.dumps(anos_200)}
    for nombre, anos, agr in (("cf_suma_300", anos_300, "suma"), ("cf_media_300", anos_300, "media"),
                              ("cf_media_200", anos_200, "media")):
        if len(anos) >= 2:
            r = cfp.tasa_contrafactual(pred, anos, agr)
            cf[nombre], cf[f"pendiente_{nombre}"], cf[f"nivel_inicial_{nombre}"] = r["tasa"], r["pendiente"], r["nivel_inicial"]
            cf[f"motivo_{nombre}"] = ""
        else:
            cf[nombre] = cf[f"pendiente_{nombre}"] = cf[f"nivel_inicial_{nombre}"] = np.nan
            cf[f"motivo_{nombre}"] = f"menos de dos años con el mínimo de días requerido: {anos}"
    cf["cf_congreso"] = conj.loc[s, "cf_tasa"]
    cf["cf_congreso_anos"] = conj.loc[s, "cf_anos"]

    # Comprobaciones
    def cerca(a, b):
        return bool(np.isclose(a, b, rtol=TOL, atol=0.0))

    def vs(nombre, a, b):
        dif = abs(a - b) / abs(b) if b else abs(a - b)
        ok = cerca(a, b)
        print(f"  [{s}] {'OK ' if ok else 'FALLA'} {nombre}: {a!r} vs {b!r} (dif. rel. {dif:.2e})", flush=True)
        if not ok:
            fallos.append(f"[{s}] {nombre}: {a!r} vs {b!r}")

    def vs_conj(nombre, fila, col):
        ref = conj.loc[s, col]
        if pd.isna(ref):
            ok = pd.isna(fila["plr_C_media"]) and bool(fila["motivo"])
            print(f"  [{s}] {'OK ' if ok else 'FALLA'} {nombre}: vacía con motivo en conjunta ({fila['motivo']!r})"
                  f" vs {fila['plr_C_media']!r}", flush=True)
            if not ok:
                fallos.append(f"[{s}] {nombre}: conjunta vacía y aquí {fila['plr_C_media']!r} / motivo {fila['motivo']!r}")
        elif pd.isna(fila["plr_C_media"]):
            fallos.append(f"[{s}] {nombre}: conjunta {ref!r} y aquí vacía ({fila['motivo']!r})")
            print(f"  [{s}] FALLA {nombre}: conjunta {ref!r} y aquí vacía", flush=True)
        else:
            vs(nombre, fila["plr_C_media"], ref)

    def fila_de(conjunto, irr):
        return next(f for f in filas if f["conjunto"] == conjunto and f["irradiancia"] == irr)

    pc = fila_de("panel_completo", "estacion")
    vs("panel_completo/estacion plr_C_media vs resultados.plr_pct", pc["plr_C_media"], res_guardados.loc[s, "plr_pct"])
    vs("panel_completo/estacion plr_C_inicial vs tabla_unidad_comun", pc["plr_C_inicial"], tuc.loc[s, "plr_C_inicial_todos"])
    vs("panel_completo/estacion plr_L_inicial vs tabla_unidad_comun", pc["plr_L_inicial"], tuc.loc[s, "plr_L_inicial_todos"])
    vs_conj("cf_congreso/estacion plr_C_media vs dml_revisada_anos_cf", fila_de("cf_congreso", "estacion"), "dml_revisada_anos_cf")
    vs_conj("rdtools_poa55/estacion plr_C_media vs dml_revisada_anos_rd_poa55", fila_de("rdtools_poa55", "estacion"),
            "dml_revisada_anos_rd_poa55")
    ps = fila_de("panel_completo", "satelite")
    vs("panel_completo/satelite plr_C_media vs wp5.plr_satelite", ps["plr_C_media"], ps["_ref_plr"])
    vs("panel_completo/satelite n_obs vs wp5.n_obs", float(ps["_n_obs"]), float(ps["_ref_n_obs"]))
    for f in filas:
        for k in ("C", "L"):
            m = f[f"plr_{k}_media"]
            if pd.isna(m):
                if not f["motivo"]:
                    fallos.append(f"[{s}] {f['conjunto']}/{f['irradiancia']} {k}: tasa vacía sin motivo")
                continue
            esperado = m / (1.0 + m * f["anos_span"] * f["d_media"] / 100.0)
            if not cerca(f[f"plr_{k}_inicial"], esperado):
                fallos.append(f"[{s}] conversión {k} {f['conjunto']}/{f['irradiancia']}: "
                              f"{f[f'plr_{k}_inicial']!r} vs {esperado!r}")
    n_conv = sum(1 for f in filas if not pd.isna(f["plr_C_media"])) * 2
    print(f"  [{s}] conversion plr_inicial = plr_media/(1+plr_media*anos*d_media/100): {n_conv} tasas revisadas"
          f"{'' if not any('conversión' in x for x in fallos) else ' (HAY FALLOS)'}", flush=True)
    for nombre, v in (("cf_suma_300", cf["cf_suma_300"]), ("cf_media_300", cf["cf_media_300"]), ("cf_media_200", cf["cf_media_200"])):
        if pd.isna(v) and not cf[f"motivo_{nombre}"]:
            fallos.append(f"[{s}] {nombre} vacía sin motivo")
    for f in filas:
        for k in ("_n_obs", "_ref_n_obs", "_ref_plr"):
            f.pop(k, None)
    return filas, cf, fallos


def resumen_sistema(s, filas, cf, conj) -> dict:
    def v(conjunto, irr, col):
        return next(f for f in filas if f["conjunto"] == conjunto and f["irradiancia"] == irr)[col]

    return {
        "system": s,
        "C_panel": v("panel_completo", "estacion", "plr_C_inicial"),
        "L_panel": v("panel_completo", "estacion", "plr_L_inicial"),
        "cf_media_200": cf["cf_media_200"],
        "cf_congreso": cf["cf_congreso"],
        "C_anos_cf_congreso": v("cf_congreso", "estacion", "plr_C_inicial"),
        "L_anos_cf_congreso": v("cf_congreso", "estacion", "plr_L_inicial"),
        "cf_suma_300": cf["cf_suma_300"],
        "cf_media_300": cf["cf_media_300"],
        "C_anos_cf_panel_300": v("cf_panel_300", "estacion", "plr_C_inicial"),
        "L_anos_cf_panel_300": v("cf_panel_300", "estacion", "plr_L_inicial"),
        "rdtools_poa55": conj.loc[s, "rd_poa55_tasa"],
        "C_anos_rd": v("rdtools_poa55", "estacion", "plr_C_inicial"),
        "L_anos_rd": v("rdtools_poa55", "estacion", "plr_L_inicial"),
        "C_sat_anos_rd": v("rdtools_poa55", "satelite", "plr_C_inicial"),
        "L_sat_anos_rd": v("rdtools_poa55", "satelite", "plr_L_inicial"),
        "C_est_muestra_sat_anos_rd": v("rdtools_poa55", "estacion_muestra_satelite", "plr_C_inicial"),
        "C_sat_panel": v("panel_completo", "satelite", "plr_C_inicial"),
        "L_sat_panel": v("panel_completo", "satelite", "plr_L_inicial"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", type=Path, default=WP6)
    args = ap.parse_args()
    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    print(f"Orden: wp6_mismos_anos.py --sistemas {' '.join(sistemas)} --salida {args.salida}", flush=True)
    t0 = time.time()

    rd_ = lambda p: pd.read_csv(p, float_precision="round_trip")  # noqa: E731
    res = rd_(RES / "wp1_auditoria" / "especificaciones" / "resultados.csv")
    res = res[(res["especificacion"] == "revisada") & (res["config"] == CONFIG)].set_index("system")
    wp5sat = rd_(SAT / "tasas_irradiancia_satelite.csv")
    wp5sat = wp5sat[wp5sat["config"] == CONFIG].set_index("system")
    ctx = {
        "conj": rd_(WP6 / "comparacion_conjunta.csv").set_index("system"),
        "res": res,
        "tuc": rd_(WP6 / "tabla_unidad_comun.csv").set_index("system"),
        "wp5sat": wp5sat,
        "cf": pd.concat([rd_(c / "counterfactual_summary.csv") for c in CARPETAS], ignore_index=True),
        "rd": pd.concat([rd_(c / "rdtools_summary.csv") for c in CARPETAS], ignore_index=True),
        "sat": {sitio: leer_power_diario(sitio) for sitio in ("alice", "yulara")},
    }

    largas, cfs, resumenes, fallos = [], [], [], []
    for s in sistemas:
        ts = time.time()
        filas, cf, f = procesar_sistema(s, ctx)
        largas.extend(filas)
        cfs.append(cf)
        resumenes.append(resumen_sistema(s, filas, cf, ctx["conj"]))
        fallos.extend(f)
        print(f"[{s}] listo en {time.time() - ts:.0f} s", flush=True)
        if fallos:
            break

    if fallos:
        raise SystemExit("Fallan comprobaciones; no se escribe nada:\n" + "\n".join(fallos))
    args.salida.mkdir(parents=True, exist_ok=True)
    cols_largas = ["system", "conjunto", "irradiancia", "anos_lista", "anos", "n_anos", "dias", "anos_span"] + COLS_TASA + [
        "reajustado", "motivo"]
    pd.DataFrame(largas)[cols_largas].to_csv(args.salida / "mismos_anos.csv", index=False, float_format="%.17g")
    pd.DataFrame(cfs).to_csv(args.salida / "contrafactual_panel.csv", index=False, float_format="%.17g")
    pd.DataFrame(resumenes).to_csv(args.salida / "mismos_anos_resumen.csv", index=False, float_format="%.17g")
    print(f"Escritos 3 archivos en {args.salida} ({len(sistemas)} sistemas). Todas las comprobaciones pasan. "
          f"Tiempo total: {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

