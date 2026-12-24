"""WP6: tabla preliminar de comparación entre DML, contrafactual y RdTools.

Lee las salidas del pipeline de comparación (Alice Springs 2011-2021 y Yulara
2016-2021) y el panel diario guardado en WP0, y escribe en
revision_igpl/resultados/wp6_metodos/:
  - comparacion_preliminar.csv
  - contraste_con_corridas_previas.csv

Convención de signo: pérdida positiva en todas las tasas. Los valores
originales del contrafactual y de RdTools (pérdida en negativo) se guardan
en columnas ``*_original``.

Uso:
    .venv/Scripts/python.exe scripts/wp6_tabla_preliminar.py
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
from soco_pv.revision.base import leer_panel_diario  # noqa: E402

warnings.filterwarnings("ignore")

CARPETA_WP6 = ROOT / "revision_igpl" / "resultados" / "wp6_metodos"
DML_ENVIADA = ROOT / "revision_igpl" / "resultados" / "wp0_base" / "enviada" / "dml_results.csv"
CARPETAS_NUEVAS = [CARPETA_WP6 / "alice_springs_2011_2021", CARPETA_WP6 / "yulara_2016_2021"]
CARPETAS_PREVIAS = {
    "outputs": ROOT / "outputs",
    "outputs/data_australia_dkasc": ROOT / "outputs" / "data_australia_dkasc",
    "outputs/data_australia_yulara": ROOT / "outputs" / "data_australia_yulara",
}
CASOS = ["poa55", "poa90"]


def _sistemas() -> list[tuple[str, str]]:
    """Lista (DS, dataset_id) ordenada de DS1 a DS21."""
    orden = sorted(pipeline.SYSTEMS.values(), key=lambda m: int(m.system_id[2:]))
    return [(m.system_id, m.file_name[:-4] if m.file_name.endswith(".csv") else m.file_name) for m in orden]


def _leer(carpeta: Path, nombre: str) -> pd.DataFrame:
    ruta = carpeta / nombre
    return pd.read_csv(ruta) if ruta.exists() else pd.DataFrame()


def _anos(texto) -> list[int]:
    if texto is None or (isinstance(texto, float) and np.isnan(texto)):
        return []
    return [int(a) for a in json.loads(texto)]


def _abrev(anos: list[int]) -> str:
    return f"{min(anos)}-{max(anos)} ({len(anos)})" if anos else ""


def _reajustar_dml(panel: pd.DataFrame, anos: list[int]) -> dict:
    """DML RF/RF (especificación enviada) sobre los años seleccionados por RdTools."""
    vacio = {"tasa": np.nan, "ic_bajo": np.nan, "ic_alto": np.nan, "dias": np.nan, "motivo": ""}
    if len(anos) < 2:
        vacio["motivo"] = "RdTools seleccionó menos de dos años o no se ejecutó"
        return vacio
    sub = panel[panel["year"].isin(anos)]
    if sub["year"].nunique() < 2:
        vacio["motivo"] = "menos de dos años de los seleccionados por RdTools están en el panel de DML"
        return vacio
    try:
        r = pipeline.estimar_dml(
            sub, features=pipeline.FEATURES, n_folds=5, n_estimators=200, learner_y="rf", learner_d="rf"
        )
    except Exception as exc:  # se documenta en la tabla, no se oculta
        vacio["motivo"] = f"estimar_dml falló: {exc}"
        return vacio
    return {
        "tasa": r["plr_pct"],
        "ic_bajo": r["ci_95_plr_low"],
        "ic_alto": r["ci_95_plr_high"],
        "dias": r["n_obs"],
        "motivo": "",
    }


def construir_comparacion() -> pd.DataFrame:
    dml = pd.read_csv(DML_ENVIADA).set_index("system")
    cf = pd.concat([_leer(c, "counterfactual_summary.csv") for c in CARPETAS_NUEVAS], ignore_index=True)
    rd = pd.concat([_leer(c, "rdtools_summary.csv") for c in CARPETAS_NUEVAS], ignore_index=True)

    filas = []
    for ds, did in _sistemas():
        panel = leer_panel_diario(ds)
        validos = panel.dropna(subset=pipeline.FEATURES + ["energy_kwh", "year"])
        anos_dml = sorted(int(a) for a in validos["year"].unique())
        d = dml.loc[ds]
        fila = {
            "system": ds,
            "dataset_id": did,
            "dml_tasa_pct": d["plr_pct"],
            "dml_ic_bajo": d["ci_95_plr_low"],
            "dml_ic_alto": d["ci_95_plr_high"],
            "dml_anos": _abrev(anos_dml),
            "dml_dias": int(d["n_obs"]),
        }

        c = cf[cf["dataset_id"] == did]
        if c.empty:
            fila.update(cf_tasa_pct=np.nan, cf_tasa_original=np.nan, cf_valid_years="", cf_motivo="sin fila en counterfactual_summary.csv")
        else:
            c = c.iloc[0]
            fila.update(
                cf_tasa_pct=-c["loss_rate_pct_per_year"],
                cf_tasa_original=c["loss_rate_pct_per_year"],
                cf_valid_years=_abrev(_anos(c["valid_years"])),
                cf_motivo="",
            )

        for caso in CASOS:
            r = rd[(rd["dataset_id"] == did) & (rd["rdtools_case"] == caso)]
            anos_rd: list[int] = []
            if r.empty:
                fila.update(
                    {f"rd_{caso}_{k}": v for k, v in dict(
                        tasa_pct=np.nan, ic_bajo=np.nan, ic_alto=np.nan, tasa_original=np.nan,
                        ic_bajo_original=np.nan, ic_alto_original=np.nan, selected_years="", status="", motivo="sin fila en rdtools_summary.csv",
                    ).items()}
                )
            else:
                r = r.iloc[0]
                anos_rd = _anos(r["selected_years"])
                ok = r["status"] == "ok"
                motivo = r["reason"] if "reason" in r.index and isinstance(r["reason"], str) else ""
                fila.update(
                    {
                        f"rd_{caso}_tasa_pct": -r["rd_pct_per_year"] if ok else np.nan,
                        f"rd_{caso}_ic_bajo": -r["rd_ci_high_pct"] if ok else np.nan,
                        f"rd_{caso}_ic_alto": -r["rd_ci_low_pct"] if ok else np.nan,
                        f"rd_{caso}_tasa_original": r["rd_pct_per_year"] if ok else np.nan,
                        f"rd_{caso}_ic_bajo_original": r["rd_ci_low_pct"] if ok else np.nan,
                        f"rd_{caso}_ic_alto_original": r["rd_ci_high_pct"] if ok else np.nan,
                        f"rd_{caso}_selected_years": _abrev(anos_rd),
                        f"rd_{caso}_status": r["status"],
                        f"rd_{caso}_motivo": motivo,
                    }
                )
            aj = _reajustar_dml(panel, anos_rd)
            fila.update(
                {
                    f"dml_aj_{caso}_tasa_pct": aj["tasa"],
                    f"dml_aj_{caso}_ic_bajo": aj["ic_bajo"],
                    f"dml_aj_{caso}_ic_alto": aj["ic_alto"],
                    f"dml_aj_{caso}_dias": aj["dias"],
                    f"dml_aj_{caso}_motivo": aj["motivo"],
                }
            )
        filas.append(fila)
        print(f"{ds} listo", flush=True)
    return pd.DataFrame(filas)


def construir_contraste() -> pd.DataFrame:
    """Valor antiguo frente al nuevo, ambos con el signo original del pipeline."""
    sistemas = {did: ds for ds, did in _sistemas()}
    nuevos_cf = pd.concat([_leer(c, "counterfactual_summary.csv") for c in CARPETAS_NUEVAS], ignore_index=True)
    nuevos_rd = pd.concat([_leer(c, "rdtools_summary.csv") for c in CARPETAS_NUEVAS], ignore_index=True)

    filas = []

    def anadir(ds, did, metodo, carpeta, v_ant, v_new, a_ant, a_new, extra=None):
        fila = {
            "system": ds,
            "dataset_id": did,
            "metodo": metodo,
            "corrida_previa": carpeta,
            "valor_antiguo": v_ant,
            "valor_nuevo": v_new,
            "diferencia": v_new - v_ant,
            "diferencia_relativa": (v_new - v_ant) / abs(v_ant) if v_ant not in (0, np.nan) and pd.notna(v_ant) else np.nan,
            "anos_antiguos": _abrev(a_ant),
            "anos_nuevos": _abrev(a_new),
            "mismos_anos": a_ant == a_new,
        }
        fila.update(extra or {})
        filas.append(fila)

    for nombre, carpeta in CARPETAS_PREVIAS.items():
        cf_a = _leer(carpeta, "counterfactual_summary.csv")
        rd_a = _leer(carpeta, "rdtools_summary.csv")
        for _, a in cf_a.iterrows():
            did = a["dataset_id"]
            if did not in sistemas:
                continue
            n = nuevos_cf[nuevos_cf["dataset_id"] == did]
            if n.empty:
                continue
            n = n.iloc[0]
            anadir(sistemas[did], did, "contrafactual", nombre, a["loss_rate_pct_per_year"], n["loss_rate_pct_per_year"],
                   _anos(a["valid_years"]), _anos(n["valid_years"]))
        for _, a in rd_a.iterrows():
            did = a["dataset_id"]
            if did not in sistemas or a["status"] != "ok":
                continue
            n = nuevos_rd[(nuevos_rd["dataset_id"] == did) & (nuevos_rd["rdtools_case"] == a["rdtools_case"])]
            if n.empty or n.iloc[0]["status"] != "ok":
                continue
            n = n.iloc[0]
            anadir(sistemas[did], did, f"rdtools_{a['rdtools_case']}", nombre, a["rd_pct_per_year"], n["rd_pct_per_year"],
                   _anos(a["selected_years"]), _anos(n["selected_years"]),
                   extra={
                       "ic_bajo_antiguo": a["rd_ci_low_pct"], "ic_alto_antiguo": a["rd_ci_high_pct"],
                       "ic_bajo_nuevo": n["rd_ci_low_pct"], "ic_alto_nuevo": n["rd_ci_high_pct"],
                       "potencia_nominal_antigua_kw": a["power_dc_rated_kw"], "potencia_nominal_nueva_kw": n["power_dc_rated_kw"],
                   })
    df = pd.DataFrame(filas)
    df["_k"] = df["system"].str[2:].astype(int)
    return df.sort_values(["_k", "metodo", "corrida_previa"]).drop(columns="_k").reset_index(drop=True)


def main() -> None:
    comp = construir_comparacion()
    comp.to_csv(CARPETA_WP6 / "comparacion_preliminar.csv", index=False, float_format="%.17g")
    cont = construir_contraste()
    cont.to_csv(CARPETA_WP6 / "contraste_con_corridas_previas.csv", index=False, float_format="%.17g")
    print(f"comparacion_preliminar.csv: {len(comp)} filas; contraste: {len(cont)} filas")


if __name__ == "__main__":
    main()

