"""WP6-C: tabla conjunta de métodos sobre años comunes, con la especificación revisada.

Escribe en revision_igpl/resultados/wp6_metodos/:
  - comparacion_conjunta.csv          una fila por sistema (DS1-DS21)
  - comparacion_conjunta_resumen.csv  una fila por par de métodos y grupo de sistemas

Convención: pérdida positiva, %/año. No reejecuta el contrafactual ni RdTools:
toma sus corridas ya hechas (comparacion_preliminar.csv y los summary de cada
corrida). DML revisada (A_RF_RF) se reajusta solo cuando hace falta restringir
los años a los de otro método.

Uso:
    .venv/Scripts/python.exe scripts/wp6_tabla_conjunta.py
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision.base import ejecutar_configuracion  # noqa: E402
from soco_pv.revision.especificacion import leer_panel  # noqa: E402

# Aviso repetido de scikit-learn con n_jobs=-1 (no afecta a los resultados).
warnings.filterwarnings("ignore", message=".*sklearn.utils.parallel.delayed.*")

RES = ROOT / "revision_igpl" / "resultados"
WP6 = RES / "wp6_metodos"
CARPETAS = [WP6 / "alice_springs_2011_2021", WP6 / "yulara_2016_2021"]
CASOS = ["poa55", "poa90"]
CONFIG = "A_RF_RF"
FUENTE_YOY = RES / "comparacion_interanual" / "resumen_por_sistema.csv"


def _csv(ruta: Path) -> pd.DataFrame:
    return pd.read_csv(ruta, float_precision="round_trip")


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


def _ajuste_anos(panel: pd.DataFrame, base: dict, anos_otro: list[int], etiqueta: str) -> dict:
    """DML revisada sobre la intersección de años; copia ``base`` si coincide con todos."""
    anos_p = _anos_panel(panel)
    inter = sorted(set(anos_p) & set(anos_otro))
    salida = {"tasa": np.nan, "dias": np.nan, "anos": "", "motivo": ""}
    if not anos_otro:
        salida["motivo"] = f"{etiqueta} no tiene años seleccionados o no se ejecutó"
        return salida
    if len(inter) < 2:
        salida["motivo"] = f"menos de dos años en común entre el panel revisado {anos_p} y {etiqueta} {anos_otro}"
        return salida
    if inter == anos_p:
        return {"tasa": base["tasa"], "dias": base["dias"], "anos": base["anos"], "motivo": ""}
    sub = panel[panel["year"].isin(inter)]
    r = ejecutar_configuracion(sub, CONFIG)
    return {
        "tasa": r["plr_pct"],
        "dias": int(r["n_obs"]),
        "anos": _abrev(inter),
        "motivo": "",
        "reajustado": True,
    }


def construir() -> pd.DataFrame:
    prel = _csv(WP6 / "comparacion_preliminar.csv").set_index("system")
    res = _csv(RES / "wp1_auditoria" / "especificaciones" / "resultados.csv")
    res = res[(res["especificacion"] == "revisada") & (res["config"] == CONFIG)].set_index("system")
    hac = _csv(RES / "wp3_incertidumbre" / "resumen.csv").set_index("system")
    prod = _csv(RES / "wp5_diagnostico" / "tasa_dias_completos_por_sistema.csv").set_index("system")
    sat = _csv(RES / "wp5_referencia_satelite" / "tasas_irradiancia_satelite.csv")
    sat = sat[sat["config"] == CONFIG].set_index("system")
    yoy = _csv(FUENTE_YOY).set_index("system")
    cf = pd.concat([_csv(c / "counterfactual_summary.csv") for c in CARPETAS], ignore_index=True)
    rd = pd.concat([_csv(c / "rdtools_summary.csv") for c in CARPETAS], ignore_index=True)

    filas = []
    for k in range(1, 22):
        ds = f"DS{k}"
        p = prel.loc[ds]
        did = p["dataset_id"]
        panel = leer_panel(ds, "revisada")
        anos_p = _anos_panel(panel)
        fila: dict = {"system": ds, "dataset_id": did, "dml_enviada": p["dml_tasa_pct"]}

        # DML revisada: reajuste completo (tasa guardada vs. reajuste, para dejar rastro)
        r = ejecutar_configuracion(panel, CONFIG)
        guardada = res.loc[ds, "plr_pct"]
        np.testing.assert_allclose(r["plr_pct"], guardada, rtol=1e-12, err_msg=f"{ds}: reajuste revisado != resultados.csv")
        fila["dml_revisada"] = guardada
        fila["dml_revisada_hac_inf"] = hac.loc[ds, "ic_hac365_inf"]
        fila["dml_revisada_hac_sup"] = hac.loc[ds, "ic_hac365_sup"]
        fila["dml_revisada_anos"] = _abrev(anos_p)
        fila["dml_revisada_dias"] = int(res.loc[ds, "n_obs"])
        fila["dml_revisada_produccion_completa"] = prod.loc[ds, "plr_cobertura_produccion"] if ds in prod.index else np.nan
        fila["dml_revisada_produccion_completa_motivo"] = "" if ds in prod.index else "sin fila en tasa_dias_completos_por_sistema.csv"
        fila["dml_revisada_satelite"] = sat.loc[ds, "plr_satelite"] if ds in sat.index else np.nan
        fila["dml_revisada_satelite_motivo"] = "" if ds in sat.index else "sin fila A_RF_RF en tasas_irradiancia_satelite.csv"
        base = {"tasa": guardada, "dias": fila["dml_revisada_dias"], "anos": fila["dml_revisada_anos"]}

        # Contrafactual
        c = cf[cf["dataset_id"] == did]
        if c.empty:
            fila.update(cf_tasa=np.nan, cf_anos="", cf_motivo="sin fila en counterfactual_summary.csv")
            anos_cf: list[int] = []
        else:
            c = c.iloc[0]
            anos_cf = _lista_anos(c["valid_years"])
            fila.update(cf_tasa=-c["loss_rate_pct_per_year"], cf_anos=_abrev(anos_cf), cf_motivo="")
            if not anos_cf:
                fila["cf_motivo"] = "el contrafactual no tiene años válidos"
        aj = _ajuste_anos(panel, base, anos_cf, "contrafactual")
        fila.update(
            dml_revisada_anos_cf=aj["tasa"], dml_revisada_anos_cf_dias=aj["dias"],
            dml_revisada_anos_cf_anos=aj["anos"], dml_revisada_anos_cf_motivo=aj["motivo"],
            dml_revisada_anos_cf_reajustado=bool(aj.get("reajustado", False)),
        )

        # RdTools
        for caso in CASOS:
            q = rd[(rd["dataset_id"] == did) & (rd["rdtools_case"] == caso)]
            anos_rd: list[int] = []
            if q.empty:
                fila.update({f"rd_{caso}_tasa": np.nan, f"rd_{caso}_ic_inf": np.nan, f"rd_{caso}_ic_sup": np.nan,
                             f"rd_{caso}_anos": "", f"rd_{caso}_status": "",
                             f"rd_{caso}_motivo": "sin fila en rdtools_summary.csv"})
            else:
                q = q.iloc[0]
                anos_rd = _lista_anos(q["selected_years"])
                ok = q["status"] == "ok"
                razon = q["reason"] if isinstance(q.get("reason"), str) else ""
                fila.update({
                    f"rd_{caso}_tasa": -q["rd_pct_per_year"] if ok else np.nan,
                    f"rd_{caso}_ic_inf": -q["rd_ci_high_pct"] if ok else np.nan,
                    f"rd_{caso}_ic_sup": -q["rd_ci_low_pct"] if ok else np.nan,
                    f"rd_{caso}_anos": _abrev(anos_rd),
                    f"rd_{caso}_status": q["status"],
                    f"rd_{caso}_motivo": "" if ok else (razon or f"status {q['status']}"),
                })
            aj = _ajuste_anos(panel, base, anos_rd, f"RdTools {caso}")
            fila.update({
                f"dml_revisada_anos_rd_{caso}": aj["tasa"],
                f"dml_revisada_anos_rd_{caso}_dias": aj["dias"],
                f"dml_revisada_anos_rd_{caso}_anos": aj["anos"],
                f"dml_revisada_anos_rd_{caso}_motivo": aj["motivo"],
                f"dml_revisada_anos_rd_{caso}_reajustado": bool(aj.get("reajustado", False)),
            })

        # YoY del artículo (misma convención que DML: pérdida positiva)
        fila["yoy_articulo"] = yoy.loc[ds, "original_yoy_pct"]
        fila["yoy_articulo_signo_original"] = yoy.loc[ds, "original_yoy_pct"]
        fila["yoy_articulo_impreso"] = yoy.loc[ds, "table5_yoy_pct"]
        filas.append(fila)
        print(f"{ds} listo", flush=True)
    return pd.DataFrame(filas)


GRUPOS = {
    "todos": range(1, 22),
    "DS1-DS5": range(1, 6),
    "alice_springs": range(1, 15),
    "yulara": range(15, 22),
}
PARES = [
    ("dml_revisada_anos_cf", "cf_tasa"),
    ("dml_revisada_anos_rd_poa55", "rd_poa55_tasa"),
    ("dml_revisada_anos_rd_poa90", "rd_poa90_tasa"),
    ("dml_revisada", "yoy_articulo"),
]


def resumen(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for a, b in PARES:
        for grupo, rango in GRUPOS.items():
            sistemas = [f"DS{k}" for k in rango]
            s = df[df["system"].isin(sistemas)][["system", a, b]].dropna()
            d = s[a] - s[b]
            fila = {"dml": a, "otro": b, "grupo": grupo, "n_sistemas": len(s)}
            if len(s):
                i = d.abs().idxmax()
                fila.update(
                    diferencia_media=d.mean(),
                    diferencia_abs_mediana=d.abs().median(),
                    diferencia_abs_max=d.abs().max(),
                    sistema_diferencia_max=s.loc[i, "system"],
                    n_signo_opuesto=int((np.sign(s[a]) * np.sign(s[b]) < 0).sum()),
                    spearman=s[a].corr(s[b], method="spearman") if len(s) >= 3 else np.nan,
                )
            else:
                fila.update(diferencia_media=np.nan, diferencia_abs_mediana=np.nan, diferencia_abs_max=np.nan,
                            sistema_diferencia_max="", n_signo_opuesto=np.nan, spearman=np.nan)
            filas.append(fila)
    return pd.DataFrame(filas)


def main() -> None:
    df = construir()
    df.to_csv(WP6 / "comparacion_conjunta.csv", index=False, float_format="%.17g")
    rs = resumen(df)
    rs.to_csv(WP6 / "comparacion_conjunta_resumen.csv", index=False, float_format="%.17g")
    print(f"comparacion_conjunta.csv: {len(df)} filas; resumen: {len(rs)} filas")


if __name__ == "__main__":
    main()

