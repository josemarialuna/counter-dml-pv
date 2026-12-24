from __future__ import annotations

import argparse
import ast
import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path
from textwrap import dedent, indent

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "data_australia_dkasc.json"
DEFAULT_INPUT_DIR = ROOT / "outputs" / "data_australia_dkasc"
DEFAULT_OUTPUT_DIR = ROOT / "revision_igpl" / "resultados" / "handoff_rdtools"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build an rdtools-only handoff package for paper updates."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Path to the analysis config JSON file.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=DEFAULT_INPUT_DIR,
        help="Directory containing the authoritative rdtools outputs.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory where the handoff package will be written.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def parse_year_list(value: object) -> list[int]:
    if value is None:
        return []
    if isinstance(value, float) and math.isnan(value):
        return []
    if isinstance(value, list):
        return [int(item) for item in value]

    raw = str(value).strip()
    if not raw:
        return []
    try:
        parsed = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return []
    if isinstance(parsed, list):
        return [int(item) for item in parsed]
    return []


def years_to_text(years: list[int]) -> str:
    return ", ".join(str(year) for year in years) if years else "None"


def maybe_round(value: object, digits: int = 3) -> object:
    if value is None:
        return pd.NA
    if isinstance(value, float) and math.isnan(value):
        return pd.NA
    return round(float(value), digits)


def format_pct_per_year(value: object, digits: int = 3) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float) and math.isnan(value):
        return "NA"
    return f"{float(value):.{digits}f}%/year"


def format_number(value: object, digits: int = 3) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float) and math.isnan(value):
        return "NA"
    return f"{float(value):.{digits}f}"


def build_results_long(rdtools_summary: pd.DataFrame) -> pd.DataFrame:
    frame = rdtools_summary.copy()
    frame["selected_year_list"] = frame["selected_years"].apply(parse_year_list)
    frame["selected_year_count"] = frame["selected_year_list"].apply(len)
    frame["selected_years_text"] = frame["selected_year_list"].apply(years_to_text)
    frame["ci_width_pct"] = frame["rd_ci_high_pct"] - frame["rd_ci_low_pct"]

    columns = [
        "dataset_id",
        "dataset_name",
        "rdtools_case",
        "status",
        "selected_year_count",
        "selected_years_text",
        "rd_pct_per_year",
        "rd_ci_low_pct",
        "rd_ci_high_pct",
        "ci_width_pct",
        "power_dc_rated_kw",
        "renormalizing_factor",
        "yoy_points",
        "used_points",
        "exceedance_level",
        "reason",
    ]
    frame = frame[columns].sort_values(["dataset_id", "rdtools_case"]).reset_index(drop=True)
    return frame


def build_results_for_manuscript(results_long: pd.DataFrame) -> pd.DataFrame:
    base = (
        results_long[["dataset_id", "dataset_name"]]
        .drop_duplicates()
        .sort_values(["dataset_id", "dataset_name"])
        .reset_index(drop=True)
    )

    keep_columns = [
        "status",
        "selected_year_count",
        "selected_years_text",
        "rd_pct_per_year",
        "rd_ci_low_pct",
        "rd_ci_high_pct",
        "ci_width_pct",
        "power_dc_rated_kw",
        "renormalizing_factor",
        "yoy_points",
        "used_points",
        "exceedance_level",
        "reason",
    ]

    for case_name in sorted(results_long["rdtools_case"].unique()):
        case_frame = (
            results_long.loc[results_long["rdtools_case"] == case_name, ["dataset_id"] + keep_columns]
            .copy()
            .rename(columns={column: f"{case_name}_{column}" for column in keep_columns})
        )
        base = base.merge(case_frame, on="dataset_id", how="left")

    if {"poa55_rd_pct_per_year", "poa90_rd_pct_per_year"}.issubset(base.columns):
        base["poa55_minus_poa90_pct_per_year"] = (
            base["poa55_rd_pct_per_year"] - base["poa90_rd_pct_per_year"]
        )
        base["abs_case_delta_pct_per_year"] = base["poa55_minus_poa90_pct_per_year"].abs()

    return base


def build_coverage_inclusion(
    coverage_summary: pd.DataFrame,
    analysis_config: dict,
) -> pd.DataFrame:
    year_start = int(analysis_config["paper_year_start"])
    year_end = int(analysis_config["paper_year_end"])

    case_lookup = {
        case["name"]: {
            "min_poa_year_coverage": float(case["min_poa_year_coverage"]),
            "min_power_year_coverage": float(case["min_power_year_coverage"]),
        }
        for case in analysis_config["rdtools_cases"]
    }

    frame = coverage_summary.copy()
    frame["in_paper_window"] = frame["year"].between(year_start, year_end)
    frame["passes_power_90"] = frame["power_coverage"] >= 0.90

    for case_name, thresholds in case_lookup.items():
        frame[f"passes_{case_name}_poa_threshold"] = (
            frame["poa_coverage"] >= thresholds["min_poa_year_coverage"]
        )
        frame[f"included_in_{case_name}"] = (
            frame["in_paper_window"]
            & (frame["power_coverage"] >= thresholds["min_power_year_coverage"])
            & frame[f"passes_{case_name}_poa_threshold"]
        )

    frame = frame.sort_values(["dataset_id", "year"]).reset_index(drop=True)
    return frame


def build_qc_flags(results_long: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for row in results_long.to_dict(orient="records"):
        flags: list[str] = []
        priority = "low"

        if row["status"] != "ok":
            flags.append("skipped_due_to_insufficient_years")
            priority = "high"
        else:
            if row["selected_year_count"] < 5:
                flags.append("selected_year_count_lt_5")
                priority = "high"

            rd_pct = row["rd_pct_per_year"]
            if pd.notna(rd_pct) and rd_pct > 0:
                flags.append("positive_rd_pct_per_year")
                priority = "high"

            if pd.notna(rd_pct) and abs(float(rd_pct)) > 5:
                flags.append("abs_rd_gt_5_pct_per_year")
                priority = "high"

            ci_low = row["rd_ci_low_pct"]
            ci_high = row["rd_ci_high_pct"]
            if pd.notna(ci_low) and pd.notna(ci_high) and float(ci_low) <= 0 <= float(ci_high):
                flags.append("confidence_interval_crosses_zero")
                if priority != "high":
                    priority = "medium"

            renorm = row["renormalizing_factor"]
            if pd.notna(renorm) and not (0.8 <= float(renorm) <= 1.2):
                flags.append("renormalizing_factor_outside_0p8_to_1p2")
                priority = "high"

        rows.append(
            {
                "dataset_id": row["dataset_id"],
                "dataset_name": row["dataset_name"],
                "rdtools_case": row["rdtools_case"],
                "review_priority": priority,
                "manual_review_needed": bool(flags),
                "flags": "; ".join(flags) if flags else "none",
            }
        )

    return pd.DataFrame(rows).sort_values(["dataset_id", "rdtools_case"]).reset_index(drop=True)


def build_figure_manifest(source_figures: list[Path], output_dir: Path) -> pd.DataFrame:
    rows: list[dict[str, str]] = []

    for source_path in sorted(source_figures):
        stem = source_path.stem
        dataset_id = stem.split("_rdtools_")[0]
        case_name = stem.split("_rdtools_")[1].replace("_degradation", "")
        rows.append(
            {
                "dataset_id": dataset_id,
                "rdtools_case": case_name,
                "source_figure": str(source_path),
                "copied_figure": str(output_dir / source_path.name),
            }
        )

    return pd.DataFrame(rows)


def summarize_findings(results_for_manuscript: pd.DataFrame, qc_flags: pd.DataFrame) -> dict[str, object]:
    per_case = {}
    for case_name in ("poa55", "poa90"):
        case_results = results_for_manuscript[
            [
                "dataset_id",
                f"{case_name}_status",
                f"{case_name}_rd_pct_per_year",
                f"{case_name}_selected_year_count",
            ]
        ].copy()
        case_results = case_results.rename(
            columns={
                f"{case_name}_status": "status",
                f"{case_name}_rd_pct_per_year": "rd_pct_per_year",
                f"{case_name}_selected_year_count": "selected_year_count",
            }
        )

        ok = case_results["status"].eq("ok").sum()
        skipped = case_results["status"].eq("skipped").sum()
        positive = (
            case_results["rd_pct_per_year"].dropna().astype(float).gt(0).sum()
            if "rd_pct_per_year" in case_results
            else 0
        )
        per_case[case_name] = {
            "ok": int(ok),
            "skipped": int(skipped),
            "positive": int(positive),
        }

    high_review = qc_flags["review_priority"].eq("high").sum()
    medium_review = qc_flags["review_priority"].eq("medium").sum()

    return {
        "dataset_count": int(results_for_manuscript["dataset_id"].nunique()),
        "per_case": per_case,
        "high_review_rows": int(high_review),
        "medium_review_rows": int(medium_review),
    }


def dataset_note(row: pd.Series, qc_flags: pd.DataFrame) -> str:
    dataset_flags = qc_flags.loc[qc_flags["dataset_id"] == row["dataset_id"]]
    high_flags = dataset_flags.loc[dataset_flags["review_priority"] == "high", "flags"].tolist()
    medium_flags = dataset_flags.loc[dataset_flags["review_priority"] == "medium", "flags"].tolist()

    poa55_status = row.get("poa55_status")
    poa90_status = row.get("poa90_status")
    poa55_rate = row.get("poa55_rd_pct_per_year")
    poa90_rate = row.get("poa90_rd_pct_per_year")
    poa55_years = row.get("poa55_selected_year_count")
    poa90_years = row.get("poa90_selected_year_count")
    case_delta = row.get("abs_case_delta_pct_per_year")

    if poa55_status == "skipped" and poa90_status == "skipped":
        return (
            "Both rdtools cases were skipped, so this dataset should stay out of the paper's "
            "quantitative comparison unless the coverage rules are revisited."
        )

    if high_flags:
        if pd.notna(poa55_rate) and pd.notna(poa90_rate):
            return (
                f"Manual review is strongly recommended. The two cases return {poa55_rate:.3f}%/year "
                f"(poa55, {int(poa55_years)} years) and {poa90_rate:.3f}%/year (poa90, {int(poa90_years)} years), "
                f"with high-priority flags: {', '.join(high_flags)}."
            )
        return (
            "Manual review is strongly recommended because at least one rdtools case is skipped or "
            f"shows a high-priority QC flag: {', '.join(high_flags)}."
        )

    if medium_flags:
        return (
            "The rdtools outputs are usable but uncertain. At least one confidence interval crosses zero, "
            f"so the dataset should be described carefully: {', '.join(medium_flags)}."
        )

    if pd.notna(case_delta) and float(case_delta) > 1.0:
        return (
            f"The two coverage cases differ by {float(case_delta):.3f} percentage points per year, so the "
            "paper should describe the result as sensitive to POA coverage filtering."
        )

    if pd.notna(poa55_rate) and pd.notna(poa90_rate):
        return (
            f"Both cases give consistent negative degradation estimates ({poa55_rate:.3f}%/year in poa55 and "
            f"{poa90_rate:.3f}%/year in poa90), making this one of the cleaner datasets for manuscript use."
        )

    return "The dataset completed without major QC flags but still benefits from the usual manual figure check."


def dataset_note_es(row: pd.Series, qc_flags: pd.DataFrame) -> str:
    dataset_flags = qc_flags.loc[qc_flags["dataset_id"] == row["dataset_id"]]
    high_flags = dataset_flags.loc[dataset_flags["review_priority"] == "high", "flags"].tolist()
    medium_flags = dataset_flags.loc[dataset_flags["review_priority"] == "medium", "flags"].tolist()

    poa55_status = row.get("poa55_status")
    poa90_status = row.get("poa90_status")
    poa55_rate = row.get("poa55_rd_pct_per_year")
    poa90_rate = row.get("poa90_rd_pct_per_year")
    poa55_years = row.get("poa55_selected_year_count")
    poa90_years = row.get("poa90_selected_year_count")
    case_delta = row.get("abs_case_delta_pct_per_year")

    if poa55_status == "skipped" and poa90_status == "skipped":
        return (
            "Ambos casos de rdtools quedaron como skipped, por lo que este dataset deberia quedar fuera "
            "de la comparacion cuantitativa salvo que se revisen las reglas de cobertura."
        )

    if high_flags:
        if pd.notna(poa55_rate) and pd.notna(poa90_rate):
            return (
                f"Se recomienda revision manual prioritaria. Los dos casos devuelven {poa55_rate:.3f}%/year "
                f"(poa55, {int(poa55_years)} anos) y {poa90_rate:.3f}%/year (poa90, {int(poa90_years)} anos), "
                f"con banderas de alta prioridad: {', '.join(high_flags)}."
            )
        return (
            "Se recomienda revision manual prioritaria porque al menos un caso rdtools quedo como skipped "
            f"o presenta una bandera de control de calidad alta: {', '.join(high_flags)}."
        )

    if medium_flags:
        return (
            "El resultado es util, pero con cautela. Al menos un intervalo de confianza cruza el cero, "
            f"por lo que conviene describirlo cuidadosamente: {', '.join(medium_flags)}."
        )

    if pd.notna(case_delta) and float(case_delta) > 1.0:
        return (
            f"Los dos filtros de cobertura difieren en {float(case_delta):.3f} puntos porcentuales por ano, "
            "asi que el resultado debe describirse como sensible al filtro POA."
        )

    if pd.notna(poa55_rate) and pd.notna(poa90_rate):
        return (
            f"Ambos casos dan degradacion negativa consistente ({poa55_rate:.3f}%/year en poa55 y "
            f"{poa90_rate:.3f}%/year en poa90), lo que lo convierte en uno de los datasets mas limpios."
        )

    return "El dataset no presenta problemas mayores, pero aun asi conviene revisar la figura correspondiente."


def dataset_report_category(row: pd.Series, qc_flags: pd.DataFrame) -> str:
    dataset_flags = qc_flags.loc[qc_flags["dataset_id"] == row["dataset_id"]]
    if row.get("poa55_status") == "skipped" and row.get("poa90_status") == "skipped":
        return "Excluido por falta de anos validos"
    if dataset_flags["review_priority"].eq("high").any():
        return "Revision manual prioritaria"
    if dataset_flags["review_priority"].eq("medium").any():
        return "Usable con cautela"
    case_delta = row.get("abs_case_delta_pct_per_year")
    if pd.notna(case_delta) and float(case_delta) > 1.0:
        return "Sensible al filtro POA"
    return "Resultado consistente"


def build_complete_report_md(
    input_dir: Path,
    analysis_config: dict,
    run_metadata: dict,
    results_for_manuscript: pd.DataFrame,
    qc_flags: pd.DataFrame,
    summary_stats: dict[str, object],
) -> str:
    clean_ids: list[str] = []
    caution_ids: list[str] = []
    sensitive_ids: list[str] = []
    review_ids: list[str] = []
    excluded_ids: list[str] = []

    table_lines = [
        "| Dataset | poa55 | poa90 | Categoria | Comentario |",
        "| --- | --- | --- | --- | --- |",
    ]

    for _, row in results_for_manuscript.sort_values("dataset_id").iterrows():
        category = dataset_report_category(row, qc_flags)
        note = dataset_note_es(row, qc_flags)
        poa55 = (
            f"{format_pct_per_year(row.get('poa55_rd_pct_per_year'))} ({int(row.get('poa55_selected_year_count', 0))} anos)"
            if row.get("poa55_status") == "ok"
            else "skipped"
        )
        poa90 = (
            f"{format_pct_per_year(row.get('poa90_rd_pct_per_year'))} ({int(row.get('poa90_selected_year_count', 0))} anos)"
            if row.get("poa90_status") == "ok"
            else "skipped"
        )
        table_lines.append(
            f"| `{row['dataset_id']}` | {poa55} | {poa90} | {category} | {note} |"
        )

        if category == "Resultado consistente":
            clean_ids.append(str(row["dataset_id"]))
        elif category == "Usable con cautela":
            caution_ids.append(str(row["dataset_id"]))
        elif category == "Sensible al filtro POA":
            sensitive_ids.append(str(row["dataset_id"]))
        elif category == "Revision manual prioritaria":
            review_ids.append(str(row["dataset_id"]))
        elif category == "Excluido por falta de anos validos":
            excluded_ids.append(str(row["dataset_id"]))

    ok_poa55 = summary_stats["per_case"]["poa55"]["ok"]
    ok_poa90 = summary_stats["per_case"]["poa90"]["ok"]
    skipped_poa55 = summary_stats["per_case"]["poa55"]["skipped"]
    skipped_poa90 = summary_stats["per_case"]["poa90"]["skipped"]

    prefix = dedent(
        f"""\
        # Informe Completo del Analisis con rdtools

        Este informe resume de forma autocontenida el analisis con `rdtools` realizado sobre la corrida
        autoritativa guardada en `{input_dir}`. El objetivo es que otra persona pueda entender:

        1. que es `rdtools` y para que se usa
        2. como se ha aplicado en este repositorio
        3. que resultados se han obtenido

        ## 1. Que es rdtools y para que se usa

        `rdtools` es una biblioteca de Python orientada al analisis tecnico de series temporales de sistemas
        fotovoltaicos. Se usa sobre todo para:

        - normalizar la produccion de un sistema FV frente a irradiancia y temperatura
        - filtrar observaciones anomales o periodos con mala calidad de datos
        - estimar tendencias de largo plazo, como degradacion o soiling

        En este trabajo nos interesa su uso para **estimar degradacion anual** a partir de un flujo
        `year-on-year` (YOY). La idea del enfoque YOY es comparar desempenos normalizados separados
        aproximadamente un ano, lo que reduce el sesgo estacional respecto a una regresion simple sobre
        produccion agregada.

        En la implementacion actual del repositorio no se usa la ruta clear-sky. Se usa la ruta
        **sensor-based**, es decir, un flujo de `rdtools` que trabaja con medidas reales de potencia,
        irradiancia POA, temperatura ambiente y viento.

        ## 2. Como se ha aplicado en este repositorio

        ### 2.1 Ventana temporal y preparacion de datos

        - Ventana del analisis: {analysis_config["paper_year_start"]}-{analysis_config["paper_year_end"]}
        - Frecuencia temporal despues de regularizar: `{analysis_config["resample_frequency"]}`
        - Version de `rdtools`: `{run_metadata["rdtools_version"]}`
        - Version de `pvlib`: `{run_metadata["pvlib_version"]}`

        Cada fichero SCADA se re-muestrea a una malla regular de `{analysis_config["resample_frequency"]}` y se
        limpian valores imposibles o claramente anomalos antes de llamar a `rdtools`.

        ### 2.2 Variables que entran en rdtools

        El objeto `TrendAnalysis` se construye con:

        - potencia medida: `power_kw` a partir de `Active_Power`
        - POA medida: `poa_global` a partir de `Radiation_Global_Tilted`
        - temperatura ambiente: `temp_air_c` a partir de `Weather_Temperature_Celsius`
        - viento: `wind_speed` a partir de `Wind_Speed`

        Despues se ejecuta `TrendAnalysis.sensor_analysis()`.

        ### 2.3 Que significa POA

        `POA` significa `plane-of-array irradiance`, es decir, la irradiancia en el plano del generador FV,
        con la misma inclinacion y orientacion que los modulos. En este proyecto la senal POA no es un modelo:
        es la medida de campo `Radiation_Global_Tilted`.

        Cuando hablamos de `poa_coverage`, nos referimos a la fraccion de timestamps de un ano en los que esa
        senal POA esta disponible tras la regularizacion y la limpieza.

        ### 2.4 Que son poa55 y poa90

        `poa55` y `poa90` **no** son dos algoritmos diferentes de `rdtools`. Son dos reglas de inclusion de anos
        previas a ejecutar el mismo analisis `sensor_analysis()`.

        - `poa55`: exige al menos 55% de cobertura anual POA y 90% de cobertura anual de potencia
        - `poa90`: exige al menos 90% de cobertura anual POA y 90% de cobertura anual de potencia

        Esto permite estudiar sensibilidad a la calidad de la senal POA:

        - `poa55` es mas permisivo y suele retener mas anos
        - `poa90` es mas estricto y puede producir resultados mas sensibles si sobreviven pocos anos

        Si despues del filtrado sobreviven menos de dos anos, el caso se marca como `skipped`.

        ### 2.5 Resumen paso a paso

        1. Se leen y regularizan los datos SCADA.
        2. Se limpian outliers y valores imposibles.
        3. Se calcula cobertura anual de potencia y POA.
        4. Se seleccionan anos dentro de la ventana {analysis_config["paper_year_start"]}-{analysis_config["paper_year_end"]} segun `poa55` o `poa90`.
        5. Se ejecuta `TrendAnalysis.sensor_analysis()` con las senales medidas.
        6. Se extrae `p50_rd`, que es la estimacion mediana de degradacion YOY de `rdtools`.

        ## 3. Resultados obtenidos

        ### 3.1 Resumen global

        - Datasets analizados: {summary_stats["dataset_count"]}
        - Casos `poa55` completados: {ok_poa55}
        - Casos `poa55` omitidos (`skipped`): {skipped_poa55}
        - Casos `poa90` completados: {ok_poa90}
        - Casos `poa90` omitidos (`skipped`): {skipped_poa90}
        - Filas con revision manual prioritaria: {summary_stats["high_review_rows"]}
        - Filas con cautela media: {summary_stats["medium_review_rows"]}

        ### 3.2 Lectura general

        - Resultados consistentes: {", ".join(clean_ids) if clean_ids else "ninguno"}
        - Resultados usables con cautela: {", ".join(caution_ids) if caution_ids else "ninguno"}
        - Resultados sensibles al filtro POA: {", ".join(sensitive_ids) if sensitive_ids else "ninguno"}
        - Resultados que requieren revision manual: {", ".join(review_ids) if review_ids else "ninguno"}
        - Datasets excluidos por falta de anos validos: {", ".join(excluded_ids) if excluded_ids else "ninguno"}

        En terminos practicos, los casos mas limpios de esta corrida son los que dan tasas negativas parecidas
        en `poa55` y `poa90`, con varios anos retenidos y sin banderas de control de calidad importantes.
        Los casos con tasas positivas, magnitudes extremas o muy pocos anos retenidos no deberian entrar en el
        texto principal del paper sin una revision manual adicional.

        ### 3.3 Tabla de resultados por dataset

        """
    )
    suffix = dedent(
        """\

        ### 3.4 Interpretacion final

        El analisis con `rdtools` de esta corrida funciona bien como rama de benchmark independiente para
        comparar despues con resultados contrafactuales, pero no todos los datasets tienen la misma calidad.
        La lectura mas prudente seria:

        - usar como resultados mas estables los datasets de la categoria "Resultado consistente"
        - tratar los datasets "Sensible al filtro POA" como analisis de sensibilidad
        - dejar los datasets de "Revision manual prioritaria" fuera de conclusiones fuertes hasta revisar graficas y contexto
        - dejar fuera de comparaciones cuantitativas los datasets "Excluido por falta de anos validos"

        ## Ficheros relacionados

        - `rdtools_explainer.pdf`: explicacion metodologica breve
        - `methods_snapshot.md`: descripcion del flujo implementado en el codigo
        - `paper_update_notes.md`: recomendaciones orientadas a actualizacion del paper
        - `data/rdtools_results_for_manuscript.csv`: tabla base para resultados
        """
    )
    return prefix + "\n".join(table_lines) + "\n" + suffix


def build_readme(
    input_dir: Path,
    output_dir: Path,
    summary_stats: dict[str, object],
) -> str:
    return dedent(
        f"""\
        # RdTools Handoff Package

        This folder is a researcher-facing package built from the authoritative run in `{input_dir}`.
        It intentionally contains **rdtools-only** material so a second researcher can prepare the
        counterfactual results separately and compare them by hand later.

        ## Suggested reading order

        1. `informe_completo_rdtools.pdf`
        2. `paper_update_notes.md`
        3. `rdtools_explainer.pdf`
        4. `data/rdtools_results_for_manuscript.csv`
        5. `data/rdtools_coverage_inclusion.csv`
        6. `figures/per_dataset/*.png`

        ## What is inside

        - `informe_completo_rdtools.pdf`: informe principal, en espanol, con contexto metodologico y resultados.
        - `informe_completo_rdtools.md`: version editable del informe principal.
        - `rdtools_explainer.pdf`: short methodological explainer with references to the original papers.
        - `rdtools_explainer.md`: editable text version of the explainer.
        - `paper_update_notes.md`: manuscript-oriented notes, dataset caveats, and comparison guidance.
        - `methods_snapshot.md`: repository-specific description of how rdtools was run here.
        - `run_provenance.json`: machine-readable record of config, versions, thresholds, and source files.
        - `data/rdtools_results_for_manuscript.csv`: one-row-per-dataset summary with both `poa55` and `poa90`.
        - `data/rdtools_results_long.csv`: long-form table, one row per dataset and rdtools case.
        - `data/rdtools_coverage_inclusion.csv`: year-by-year inclusion logic for `rdtools`.
        - `data/rdtools_qc_flags.csv`: triage flags for manual review.
        - `data/rdtools_package.xlsx`: single workbook with the main tables as separate sheets.
        - `figures/per_dataset/*.png`: rdtools degradation plots copied into this standalone package.

        ## Quick terminology

        - `POA` means `plane-of-array irradiance`, here taken from the measured `Radiation_Global_Tilted` signal.
        - `poa55` and `poa90` are **not** two different rdtools algorithms. They are two dataset-filtering cases
          that decide which years are allowed into the same sensor-based rdtools YOY analysis.
        - `poa55` requires at least 55% annual POA coverage and 90% annual power coverage.
        - `poa90` requires at least 90% annual POA coverage and 90% annual power coverage.

        ## Snapshot

        - Datasets in package: {summary_stats["dataset_count"]}
        - `poa55` successful runs: {summary_stats["per_case"]["poa55"]["ok"]}
        - `poa55` skipped runs: {summary_stats["per_case"]["poa55"]["skipped"]}
        - `poa90` successful runs: {summary_stats["per_case"]["poa90"]["ok"]}
        - `poa90` skipped runs: {summary_stats["per_case"]["poa90"]["skipped"]}
        - QC rows marked high review priority: {summary_stats["high_review_rows"]}
        - QC rows marked medium review priority: {summary_stats["medium_review_rows"]}

        ## Important scope note

        This package does **not** include counterfactual summary tables. The idea is to keep the rdtools
        evidence cleanly separated for manual comparison at manuscript time.
        """
    )


def build_methods_snapshot(analysis_config: dict, run_metadata: dict, input_dir: Path) -> str:
    cases = analysis_config["rdtools_cases"]
    case_lines = "\n".join(
        f"- `{case['name']}`: minimum POA year coverage {case['min_poa_year_coverage']}, "
        f"minimum power year coverage {case['min_power_year_coverage']}"
        for case in cases
    )

    prefix = dedent(
        f"""\
        # RdTools Method Snapshot

        This note describes the **actual repository implementation** used to produce the rdtools outputs
        packaged in this folder.

        ## Source run

        - Source output directory: `{input_dir}`
        - Config file recorded by the run: `{run_metadata["config_path"]}`
        - rdtools version: `{run_metadata["rdtools_version"]}`
        - pvlib version: `{run_metadata["pvlib_version"]}`

        ## Time window

        - Paper window start: {analysis_config["paper_year_start"]}
        - Paper window end: {analysis_config["paper_year_end"]}
        - Native resample frequency before rdtools: `{analysis_config["resample_frequency"]}`

        ## rdtools workflow used here

        - The repository uses `TrendAnalysis.sensor_analysis()`, not the clear-sky workflow.
        - The power signal passed to rdtools is the resampled `Active_Power` series renamed as `power_kw`.
        - The irradiance signal passed to rdtools is measured POA irradiance from `Radiation_Global_Tilted`.
        - Ambient temperature comes from `Weather_Temperature_Celsius`.
        - Wind speed comes from `Wind_Speed`; missing wind values are filled with the series median, or `1.0` if wind is entirely missing.
        - rdtools is asked to aggregate at daily frequency inside the analysis object.

        ## What POA means here

        - `POA` stands for `plane-of-array irradiance`.
        - In this repository it is the irradiance measured in the plane of the modules, not horizontal irradiance.
        - The pipeline maps the CSV signal `Radiation_Global_Tilted` to the internal rdtools input `poa_global`.
        - Annual `poa_coverage` means the fraction of timestamps in a year where that POA signal is present after regularization and cleaning.

        ## Per-case inclusion rules

        """
    )
    suffix = dedent(
        f"""\

        These case names are local shorthand used by this repository. They do **not** mean separate rdtools
        methods, and they do **not** refer to irradiance levels such as 55 W/m2 or 90 W/m2. They only encode
        annual coverage thresholds for deciding which years are kept before the same rdtools analysis is run.

        In practical terms:

        - `poa55` is the more permissive inclusion case.
        - `poa90` is the stricter inclusion case.
        - A year is selected only if it lies inside the paper window, its annual `power_coverage` passes the
          threshold, and its annual `poa_coverage` passes the threshold.
        - If fewer than two years survive the filter, the rdtools case is marked as `skipped`.

        ## Step-by-step summary of the implemented analysis

        1. The raw SCADA file is resampled to `{analysis_config["resample_frequency"]}` and obvious outliers are cleaned.
        2. Annual coverage is computed for power and POA.
        3. Years inside the paper window are filtered using the `poa55` or `poa90` thresholds.
        4. The surviving years are passed to `TrendAnalysis(...)` with measured power, POA, ambient temperature, and wind speed.
        5. The code runs `sensor_analysis()`.
        6. The reported degradation result is `p50_rd`, the median year-on-year degradation estimate returned by rdtools.


        ## Default physical assumptions used when dataset metadata is missing

        - `gamma_pdc`: {analysis_config["rdtools_default_gamma_pdc"]}
        - temperature model: `{analysis_config["rdtools_default_temperature_model"]}`
        - `power_dc_rated_kw`: estimated from the 99.5th percentile of positive power observations when not specified in the config

        ## Interpretation note

        The resulting `rd_pct_per_year` values are rdtools year-on-year degradation estimates from a
        sensor-based normalized-yield workflow. They should not be described as counterfactual performance-loss
        estimates, and they remain sensitive to irradiance sensor quality, year selection, and the POA coverage filter.
        """
    )
    return prefix + case_lines + "\n\n" + suffix


def build_rdtools_explainer_md(analysis_config: dict, run_metadata: dict) -> str:
    return dedent(
        f"""\
        # RdTools Explainer for the Paper Update

        ## 1. What rdtools is

        `rdtools` is an open-source Python toolkit for technical analysis of photovoltaic time-series data.
        In practice, it is widely used to normalize PV production data, filter anomalous observations, aggregate
        the resulting signal, and estimate long-term degradation and soiling trends.

        The official documentation describes the trend workflow as a sequence of normalization, filtering,
        aggregation, additional anomaly filtering, and final degradation analysis. The preferred degradation-rate
        estimator in the package is the year-on-year (YOY) method.

        ## 2. Why the YOY method matters

        The YOY approach compares normalized performance values that are separated by roughly one year, so the
        comparison is made between points at similar times of year. This reduces bias from seasonality relative
        to simpler regressions on raw or weakly filtered annual data. The 2016 methodology-comparison paper
        by Jordan, Deceglie, and Kurtz argues that YOY methods tend to outperform regression methods when the
        data contain outliers, seasonality, or strong soiling effects.

        The 2018 IEEE Journal of Photovoltaics paper by Jordan et al. formalized a robust rdtools-style
        degradation workflow that combines a normalized performance signal with a YOY degradation-rate
        distribution. In that paper, the median of the YOY distribution is treated as the representative
        degradation estimate and the distribution width is used to characterize uncertainty.

        ## 3. Sensor-based versus clear-sky workflows

        rdtools supports more than one normalization path. The two most important in this context are:

        - sensor-based analysis, which uses measured irradiance and temperature data
        - clear-sky analysis, which uses modeled irradiance and temperature data

        The clear-sky variant is useful when the irradiance sensor may drift, become misaligned, or be
        unavailable. However, the official documentation still treats the sensor-based workflow as the main
        analysis path when reliable ground measurements exist, while recommending satellite or clear-sky runs
        as a cross-check against possible sensor drift.

        ## 4. What this repository actually does

        This repository uses the **sensor-based** rdtools path:

        - `TrendAnalysis.sensor_analysis()`
        - measured POA irradiance from `Radiation_Global_Tilted`
        - ambient temperature from `Weather_Temperature_Celsius`
        - wind speed from `Wind_Speed`
        - daily aggregation inside rdtools

        It does **not** run the clear-sky or satellite cross-check. That distinction matters when writing the
        paper update: these results should be presented as sensor-based YOY degradation estimates, not as a
        fully sensor-independent benchmark.

        ## 5. What POA means in this project

        `POA` means `plane-of-array irradiance`, which is the irradiance incident on the PV modules in their
        actual tilt and orientation. In this repository the POA signal comes from the measured field variable
        `Radiation_Global_Tilted`, which is mapped internally to `poa_global` before calling rdtools.

        When the package talks about annual `poa_coverage`, it means the fraction of timestamps in a given year
        for which that measured POA signal is available after the regularization and cleaning steps.

        ## 6. How the two rdtools cases in this package work

        The package contains two rdtools filtering cases:

        - `poa55`: minimum POA coverage {analysis_config["rdtools_cases"][0]["min_poa_year_coverage"]}, minimum power coverage {analysis_config["rdtools_cases"][0]["min_power_year_coverage"]}
        - `poa90`: minimum POA coverage {analysis_config["rdtools_cases"][1]["min_poa_year_coverage"]}, minimum power coverage {analysis_config["rdtools_cases"][1]["min_power_year_coverage"]}

        These are **not** two different rdtools algorithms. They are two local inclusion rules used before
        running the same sensor-based rdtools YOY workflow. They also do **not** mean irradiance values such as
        55 W/m2 or 90 W/m2. The numbers refer only to annual data-coverage thresholds.

        Both cases operate on the paper window {analysis_config["paper_year_start"]}-{analysis_config["paper_year_end"]}. The stricter
        `poa90` case keeps fewer years, which can make the estimate more conservative from a data-quality point
        of view but also less stable when only a handful of years survive the filter.

        In practical terms:

        - `poa55` keeps a year if POA coverage is at least 55% and power coverage is at least 90%.
        - `poa90` keeps a year if POA coverage is at least 90% and power coverage is at least 90%.
        - If fewer than two years survive the filter, that rdtools case is marked as `skipped`.

        ## 7. Step-by-step description of the implemented rdtools analysis

        1. The raw SCADA data are resampled to `{analysis_config["resample_frequency"]}`.
        2. Obvious outliers and impossible values in power, POA, temperature, rainfall, and wind are removed or set to missing.
        3. Annual power and POA coverage are computed.
        4. Years are filtered using the paper window plus the `poa55` or `poa90` thresholds.
        5. The surviving years are passed to rdtools as measured power, POA, ambient temperature, and wind speed.
        6. The code runs `TrendAnalysis.sensor_analysis()`.
        7. The final rdtools result reported in the tables is `rd_pct_per_year`, which comes from rdtools `p50_rd`, the median YOY degradation estimate.

        ## 8. How to interpret the packaged rdtools tables

        - `rd_pct_per_year`: the estimated annual degradation rate from rdtools
        - `rd_ci_low_pct`, `rd_ci_high_pct`: confidence interval bounds reported by rdtools
        - `selected_years_text`: which years survived the coverage filter for that rdtools case
        - `selected_year_count`: how many years were actually used
        - `renormalizing_factor`: rdtools internal recentering factor for the normalized-yield signal
        - `yoy_points`, `used_points`: rough indicators of how much data fed the YOY calculation

        In manuscript terms, a dataset is stronger when both `poa55` and `poa90` give similar negative rates,
        several years survive the filter, and the confidence interval stays on one side of zero.

        ## 9. Versions used in this run

        - rdtools version: `{run_metadata["rdtools_version"]}`
        - pvlib version: `{run_metadata["pvlib_version"]}`

        ## 10. Suggested citation set

        For a paper update based on these files, the minimum citation set should include:

        1. Jordan, Dirk; Deline, Chris; Kurtz, Sarah; Kimball, Gregory; Anderson, Mike. "Robust PV Degradation Methodology and Application." *IEEE Journal of Photovoltaics* 8(2), 525-531 (2018). DOI: https://doi.org/10.1109/JPHOTOV.2017.2779779
        2. Jordan, Dirk; Deceglie, Michael; Kurtz, Sarah. "PV Degradation Methodology Comparison -- A Basis for a Standard." *43rd IEEE Photovoltaic Specialists Conference* (2016). DOI: https://doi.org/10.1109/PVSC.2016.7749593
        3. rdtools documentation, especially the overview and `degradation_year_on_year` API pages: https://rdtools.readthedocs.io/en/latest/

        ## 11. References used for this explainer

        - Official rdtools overview documentation
        - Official `degradation_year_on_year` API documentation
        - NREL/NLR rdtools project page
        - Jordan et al. 2018
        - Jordan et al. 2016
        """
    )


def build_paper_update_notes(
    results_for_manuscript: pd.DataFrame,
    qc_flags: pd.DataFrame,
    analysis_config: dict,
) -> str:
    summary = summarize_findings(results_for_manuscript, qc_flags)

    dataset_lines = []
    for _, row in results_for_manuscript.sort_values("dataset_id").iterrows():
        dataset_lines.append(f"- `{row['dataset_id']}` ({row['dataset_name']}): {dataset_note(row, qc_flags)}")
    dataset_notes_block = indent("\n".join(dataset_lines), " " * 8)

    return dedent(
        f"""\
        # Paper Update Notes

        ## Scope

        This note is intentionally limited to the **rdtools side** of the analysis. Counterfactual results are
        excluded on purpose so another researcher can generate them independently and compare both methods by hand.

        ## Recommended files for manuscript work

        - Use `data/rdtools_results_for_manuscript.csv` as the main source table.
        - Use `data/rdtools_coverage_inclusion.csv` to justify year inclusion or exclusion.
        - Use `figures/per_dataset/*_rdtools_*.png` for dataset-level figures.
        - Keep `rdtools_explainer.pdf` nearby while drafting the Methods section.

        ## High-level observations from this run

        - Total datasets in scope: {summary["dataset_count"]}
        - `poa55`: {summary["per_case"]["poa55"]["ok"]} successful runs, {summary["per_case"]["poa55"]["skipped"]} skipped runs
        - `poa90`: {summary["per_case"]["poa90"]["ok"]} successful runs, {summary["per_case"]["poa90"]["skipped"]} skipped runs
        - Rows marked high review priority in `rdtools_qc_flags.csv`: {summary["high_review_rows"]}
        - Rows marked medium review priority in `rdtools_qc_flags.csv`: {summary["medium_review_rows"]}

        ## Interpretation guidance

        - `POA` means `plane-of-array irradiance`, here measured through `Radiation_Global_Tilted`.
        - `poa55` and `poa90` are local filtering labels, not different rdtools algorithms.
        - The `poa55` case is the more inclusive sensitivity case. It usually retains more years and is therefore
          often the more stable descriptor of the sensor-based rdtools workflow in this dataset collection.
        - The `poa90` case is the stricter sensitivity case. It is useful for showing how the answer changes when
          POA coverage quality is tightened, but it can become unstable when only a few years survive the filter.
        - Because this repository uses `sensor_analysis()` rather than a clear-sky or satellite cross-check, the
          paper should avoid overstating these results as sensor-independent truth.
        - rdtools estimates here are degradation-rate estimates from normalized yield. They should not be labeled
          as counterfactual performance-loss estimates.

        ## Dataset-by-dataset notes

{dataset_notes_block}

        ## Suggested manuscript handling

        1. Present rdtools as a separate benchmark branch, not as a replacement for the counterfactual method.
        2. Report both `poa55` and `poa90` in supplementary material, or state one as the primary case and the
           other as a sensitivity analysis.
        3. Call out datasets with skipped runs, positive degradation rates, confidence intervals crossing zero, or
           very few retained years as manual-review cases rather than headline results.
        4. When discussing differences later against the counterfactual method, compare only after verifying that
           both methods refer to the same year window ({analysis_config["paper_year_start"]}-{analysis_config["paper_year_end"]}) and similar data-availability assumptions.

        ## Manual comparison checklist for the second researcher

        1. Check `selected_years_text` before comparing any rdtools result with an external counterfactual number.
        2. Review the per-dataset rdtools PNGs for every dataset that lands in the final paper table.
        3. Treat `poa90` outputs based on fewer than five retained years as sensitivity checks, not strong primary evidence.
        4. Review every dataset flagged in `data/rdtools_qc_flags.csv` before turning it into a manuscript claim.
        5. If a dataset shows non-physical positive degradation or extremely large magnitudes, confirm whether the issue stems from sensor quality, retained-year scarcity, or system changes before inclusion.
        """
    )


def write_text(path: Path, content: str) -> None:
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def write_workbook(path: Path, sheets: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for sheet_name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=sheet_name[:31], index=False)


def copy_rdtools_figures(input_dir: Path, target_dir: Path) -> list[Path]:
    ensure_dir(target_dir)
    source_figure_dir = input_dir / "figures"
    source_paths = sorted(source_figure_dir.glob("*_rdtools_*_degradation.png"))
    copied_paths: list[Path] = []

    for source_path in source_paths:
        destination = target_dir / source_path.name
        shutil.copy2(source_path, destination)
        copied_paths.append(source_path)

    return copied_paths


def draw_page_number(canvas, doc) -> None:
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(195 * mm, 10 * mm, f"Page {doc.page}")


def build_explainer_pdf(
    path: Path,
    analysis_config: dict,
    run_metadata: dict,
) -> None:
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        spaceAfter=8,
    )
    heading = ParagraphStyle(
        "Heading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        spaceBefore=10,
        spaceAfter=6,
    )
    subheading = ParagraphStyle(
        "SubHeading",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=13,
        spaceBefore=8,
        spaceAfter=4,
    )

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title="RdTools Explainer for the Paper Update",
        author="OpenAI Codex",
    )

    story = [
        Paragraph("RdTools Explainer for the Paper Update", styles["Title"]),
        Spacer(1, 4),
        Paragraph(
            (
                "This document explains what rdtools is, how the year-on-year workflow works, "
                "and how the current repository used rdtools for the DKASC update package."
            ),
            body,
        ),
        Paragraph("1. What rdtools is", heading),
        Paragraph(
            (
                "Rdtools is an open-source Python toolkit for technical analysis of photovoltaic "
                "time-series data. Its main role in this package is long-term degradation-rate "
                "estimation from normalized PV yield signals."
            ),
            body,
        ),
        Paragraph("2. Core analysis idea", heading),
        Paragraph(
            (
                "The official rdtools trend workflow can be summarized as: normalize the power "
                "signal, filter problematic observations, aggregate the signal, apply additional "
                "anomaly filtering, and then estimate degradation. The preferred degradation "
                "estimator in the package is the year-on-year method."
            ),
            body,
        ),
        Paragraph("3. Why year-on-year is important", heading),
        Paragraph(
            (
                "The year-on-year method compares normalized performance values separated by about "
                "one year. Because each comparison is made at a similar point in the seasonal cycle, "
                "the method is less sensitive to seasonality than a simple regression on raw annual "
                "production. Jordan, Deceglie, and Kurtz (2016) showed that year-on-year approaches "
                "often outperform regression approaches when outliers, seasonality, or strong soiling "
                "effects are present."
            ),
            body,
        ),
        Paragraph("4. Sensor-based and clear-sky variants", heading),
        Paragraph(
            (
                "Rdtools supports both sensor-based and clear-sky style workflows. The 2018 Jordan "
                "et al. paper emphasized a robust workflow that can benefit from modeled clear-sky "
                "inputs when irradiance sensors drift or are misaligned. The current repository, "
                "however, uses the sensor-based TrendAnalysis.sensor_analysis() path with measured "
                "POA irradiance."
            ),
            body,
        ),
        Paragraph("5. What this repository actually ran", heading),
    ]

    settings_table = Table(
        [
            ["Setting", "Value"],
            ["rdtools version", str(run_metadata["rdtools_version"])],
            ["pvlib version", str(run_metadata["pvlib_version"])],
            ["Paper window", f'{analysis_config["paper_year_start"]}-{analysis_config["paper_year_end"]}'],
            ["Resample frequency", str(analysis_config["resample_frequency"])],
            ["Main workflow", "TrendAnalysis.sensor_analysis()"],
            ["POA signal", "Measured Radiation_Global_Tilted"],
            ["Temperature signal", "Measured Weather_Temperature_Celsius"],
            ["Case poa55", "min_poa_year_coverage=0.55, min_power_year_coverage=0.90"],
            ["Case poa90", "min_poa_year_coverage=0.90, min_power_year_coverage=0.90"],
            ["Default gamma_pdc", str(analysis_config["rdtools_default_gamma_pdc"])],
            ["Default temperature model", str(analysis_config["rdtools_default_temperature_model"])],
        ],
        colWidths=[48 * mm, 112 * mm],
        hAlign="LEFT",
    )
    settings_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e7f5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LEADING", (0, 0), (-1, -1), 11),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fbff")]),
            ]
        )
    )
    story.extend(
        [
            settings_table,
            Spacer(1, 8),
            Paragraph("6. What POA means here", heading),
            Paragraph(
                (
                    "POA means plane-of-array irradiance. In this project it refers to the irradiance "
                    "measured in the plane of the PV modules, using the field signal "
                    "Radiation_Global_Tilted. Annual POA coverage is the fraction of timestamps in a "
                    "year where that signal is available after regularization and cleaning."
                ),
                body,
            ),
            Paragraph("7. What poa55 and poa90 actually mean", heading),
            Paragraph(
                (
                    "The labels poa55 and poa90 are local filtering cases defined in this repository. "
                    "They are not two different rdtools algorithms, and they do not refer to irradiance "
                    "levels such as 55 W/m2 or 90 W/m2. They only specify the annual coverage threshold "
                    "required for the measured POA signal before the same rdtools sensor-analysis workflow "
                    "is run."
                ),
                body,
            ),
            Paragraph(
                (
                    "In practical terms, poa55 keeps years with at least 55% annual POA coverage and "
                    "90% annual power coverage, while poa90 keeps only years with at least 90% annual "
                    "POA coverage and 90% annual power coverage. If fewer than two years survive, the "
                    "case is skipped."
                ),
                body,
            ),
            Paragraph("8. Step-by-step summary of the implemented analysis", heading),
            Paragraph(
                (
                    "The repository first resamples the SCADA data, cleans obvious outliers, computes "
                    "annual power and POA coverage, selects years with the poa55 or poa90 thresholds, "
                    "and then passes the surviving data to TrendAnalysis with measured power, POA, "
                    "ambient temperature, and wind speed. The code runs sensor_analysis() and reports "
                    "the rdtools median year-on-year degradation result, p50_rd."
                ),
                body,
            ),
            Paragraph("9. How to read the handoff tables", heading),
            Paragraph(
                (
                    "The main publication table is rdtools_results_for_manuscript.csv. Each dataset gets "
                    "one row, with separate columns for the poa55 and poa90 sensitivity cases. The key "
                    "quantity is rd_pct_per_year, which is the rdtools degradation-rate estimate. The "
                    "confidence interval bounds are rd_ci_low_pct and rd_ci_high_pct."
                ),
                body,
            ),
            Paragraph("10. Important caveats for the paper update", heading),
            Paragraph(
                (
                    "These outputs should be described as sensor-based rdtools year-on-year degradation "
                    "estimates. They are not counterfactual performance-loss results. Because no clear-sky "
                    "or satellite cross-check was run in this repository, sensor quality remains an important "
                    "interpretive caveat."
                ),
                body,
            ),
            Paragraph("11. Recommended references", heading),
            Paragraph(
                (
                    "Jordan, D., Deline, C., Kurtz, S., Kimball, G., and Anderson, M. Robust PV "
                    "Degradation Methodology and Application. IEEE Journal of Photovoltaics 8(2), "
                    "525-531, 2018. DOI: 10.1109/JPHOTOV.2017.2779779."
                ),
                body,
            ),
            Paragraph(
                (
                    "Jordan, D., Deceglie, M., and Kurtz, S. PV Degradation Methodology Comparison -- "
                    "A Basis for a Standard. 43rd IEEE Photovoltaic Specialists Conference, 2016. "
                    "DOI: 10.1109/PVSC.2016.7749593."
                ),
                body,
            ),
            Paragraph(
                (
                    "Rdtools official documentation, especially the overview and the "
                    "degradation_year_on_year API reference: "
                    "<link href='https://rdtools.readthedocs.io/en/latest/'>https://rdtools.readthedocs.io/en/latest/</link>."
                ),
                body,
            ),
            Paragraph(
                (
                    "NREL/NLR rdtools project page: "
                    "<link href='https://www.nrel.gov/pv/rdtools'>https://www.nrel.gov/pv/rdtools</link>."
                ),
                body,
            ),
            PageBreak(),
            Paragraph("Reference Notes", heading),
            Paragraph(
                (
                    "Jordan et al. (2018) is the key methodological reference for the robust rdtools-style "
                    "degradation workflow. Jordan et al. (2016) is the clearest source for why year-on-year "
                    "degradation can be preferable to regression-based methods under realistic data problems. "
                    "The current repository used the rdtools sensor-based workflow rather than the clear-sky "
                    "variant, so the explainer should be read together with methods_snapshot.md."
                ),
                body,
            ),
        ]
    )

    doc.build(story, onFirstPage=draw_page_number, onLaterPages=draw_page_number)


def build_complete_report_pdf(
    path: Path,
    input_dir: Path,
    analysis_config: dict,
    run_metadata: dict,
    results_for_manuscript: pd.DataFrame,
    qc_flags: pd.DataFrame,
    summary_stats: dict[str, object],
) -> None:
    styles = getSampleStyleSheet()
    body = ParagraphStyle(
        "CompleteBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        spaceAfter=8,
    )
    heading = ParagraphStyle(
        "CompleteHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        spaceBefore=10,
        spaceAfter=6,
    )
    small = ParagraphStyle(
        "CompleteSmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        spaceAfter=4,
    )

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=14 * mm,
        title="Informe Completo del Analisis con rdtools",
        author="OpenAI Codex",
    )

    clean_ids: list[str] = []
    caution_ids: list[str] = []
    sensitive_ids: list[str] = []
    review_ids: list[str] = []
    excluded_ids: list[str] = []
    result_rows = [["Dataset", "poa55", "poa90", "Categoria"]]

    for _, row in results_for_manuscript.sort_values("dataset_id").iterrows():
        category = dataset_report_category(row, qc_flags)
        poa55 = (
            f"{format_pct_per_year(row.get('poa55_rd_pct_per_year'))}\n({int(row.get('poa55_selected_year_count', 0))} anos)"
            if row.get("poa55_status") == "ok"
            else "skipped"
        )
        poa90 = (
            f"{format_pct_per_year(row.get('poa90_rd_pct_per_year'))}\n({int(row.get('poa90_selected_year_count', 0))} anos)"
            if row.get("poa90_status") == "ok"
            else "skipped"
        )
        result_rows.append(
            [
                Paragraph(str(row["dataset_id"]), small),
                Paragraph(poa55, small),
                Paragraph(poa90, small),
                Paragraph(category, small),
            ]
        )

        if category == "Resultado consistente":
            clean_ids.append(str(row["dataset_id"]))
        elif category == "Usable con cautela":
            caution_ids.append(str(row["dataset_id"]))
        elif category == "Sensible al filtro POA":
            sensitive_ids.append(str(row["dataset_id"]))
        elif category == "Revision manual prioritaria":
            review_ids.append(str(row["dataset_id"]))
        elif category == "Excluido por falta de anos validos":
            excluded_ids.append(str(row["dataset_id"]))

    results_table = Table(
        result_rows,
        colWidths=[46 * mm, 34 * mm, 34 * mm, 56 * mm],
        repeatRows=1,
        hAlign="LEFT",
    )
    results_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e7f5")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fbff")]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )

    story = [
        Paragraph("Informe Completo del Analisis con rdtools", styles["Title"]),
        Spacer(1, 4),
        Paragraph(
            (
                "Este informe resume en un unico documento que es rdtools, como se ha aplicado en este "
                f"repositorio y que resultados se han obtenido a partir de la corrida guardada en {input_dir}."
            ),
            body,
        ),
        Paragraph("1. Que es rdtools y para que se usa", heading),
        Paragraph(
            (
                "rdtools es una biblioteca de Python para el analisis tecnico de series temporales "
                "fotovoltaicas. Se utiliza para normalizar la produccion FV, filtrar datos anomales y "
                "estimar tendencias de largo plazo como degradacion o soiling."
            ),
            body,
        ),
        Paragraph(
            (
                "En esta corrida interesa especialmente su uso para degradacion year-on-year (YOY). "
                "El resultado principal es una tasa anual estimada a partir de comparaciones entre puntos "
                "normalizados separados aproximadamente un ano."
            ),
            body,
        ),
        Paragraph("2. Como se ha aplicado", heading),
        Paragraph(
            (
                f"La ventana de analisis usada es {analysis_config['paper_year_start']}-{analysis_config['paper_year_end']}, "
                f"con datos regularizados a {analysis_config['resample_frequency']}. El flujo ejecutado es "
                "TrendAnalysis.sensor_analysis(), por lo que se trata de una aplicacion sensor-based y no clear-sky."
            ),
            body,
        ),
        Paragraph(
            (
                "Las senales que entran en rdtools son potencia medida, POA medida, temperatura ambiente "
                "y viento. La POA procede de Radiation_Global_Tilted. POA significa plane-of-array "
                "irradiance, es decir, la irradiancia en el plano de los modulos."
            ),
            body,
        ),
        Paragraph(
            (
                "Los casos poa55 y poa90 no son dos algoritmos distintos, sino dos filtros de inclusion "
                "de anos previos a ejecutar el mismo analisis. poa55 exige al menos 55% de cobertura anual "
                "POA y 90% de cobertura anual de potencia; poa90 exige 90% de cobertura anual POA y 90% "
                "de cobertura anual de potencia."
            ),
            body,
        ),
        Paragraph(
            (
                "Si tras aplicar el filtro sobreviven menos de dos anos, el caso se marca como skipped. "
                "Si sobrevive un conjunto valido de anos, el codigo llama a rdtools y reporta p50_rd, la "
                "estimacion mediana de degradacion YOY."
            ),
            body,
        ),
        Paragraph("3. Resultados obtenidos", heading),
        Paragraph(
            (
                f"Se analizaron {summary_stats['dataset_count']} datasets. En poa55 se completaron "
                f"{summary_stats['per_case']['poa55']['ok']} casos y se omitieron "
                f"{summary_stats['per_case']['poa55']['skipped']}. En poa90 se completaron "
                f"{summary_stats['per_case']['poa90']['ok']} casos y se omitieron "
                f"{summary_stats['per_case']['poa90']['skipped']}."
            ),
            body,
        ),
        Paragraph(
            (
                f"Resultados consistentes: {', '.join(clean_ids) if clean_ids else 'ninguno'}. "
                f"Usables con cautela: {', '.join(caution_ids) if caution_ids else 'ninguno'}. "
                f"Sensibles al filtro POA: {', '.join(sensitive_ids) if sensitive_ids else 'ninguno'}. "
                f"Con revision manual prioritaria: {', '.join(review_ids) if review_ids else 'ninguno'}. "
                f"Excluidos por falta de anos validos: {', '.join(excluded_ids) if excluded_ids else 'ninguno'}."
            ),
            body,
        ),
        results_table,
        Spacer(1, 8),
        Paragraph("Comentarios por dataset", heading),
    ]

    for _, row in results_for_manuscript.sort_values("dataset_id").iterrows():
        story.append(
            Paragraph(
                f"<b>{row['dataset_id']}</b>: {dataset_note_es(row, qc_flags)}",
                body,
            )
        )

    story.extend(
        [
            Paragraph("Conclusion", heading),
            Paragraph(
                (
                    "El paquete rdtools de esta corrida sirve bien como rama de benchmark independiente, "
                    "pero no todos los datasets deben tratarse igual. Los resultados consistentes pueden "
                    "usarse como evidencia mas fuerte, mientras que los casos sensibles al filtro POA o con "
                    "banderas de control de calidad requieren una interpretacion mas prudente."
                ),
                body,
            ),
            Paragraph(
                (
                    f"Versiones de software usadas: rdtools {run_metadata['rdtools_version']} y pvlib "
                    f"{run_metadata['pvlib_version']}."
                ),
                body,
            ),
        ]
    )

    doc.build(story, onFirstPage=draw_page_number, onLaterPages=draw_page_number)


def main() -> None:
    args = parse_args()

    config_payload = load_json(args.config)
    analysis_config = config_payload["analysis"]

    rdtools_summary_path = args.input_dir / "rdtools_summary.csv"
    coverage_summary_path = args.input_dir / "coverage_summary.csv"
    run_metadata_path = args.input_dir / "run_metadata.json"

    rdtools_summary = pd.read_csv(rdtools_summary_path)
    coverage_summary = pd.read_csv(coverage_summary_path)
    run_metadata = load_json(run_metadata_path)

    output_dir = args.output_dir
    data_dir = output_dir / "data"
    figures_dir = output_dir / "figures"
    per_dataset_figures_dir = figures_dir / "per_dataset"

    ensure_dir(output_dir)
    ensure_dir(data_dir)
    ensure_dir(figures_dir)
    ensure_dir(per_dataset_figures_dir)

    results_long = build_results_long(rdtools_summary)
    results_for_manuscript = build_results_for_manuscript(results_long)
    coverage_inclusion = build_coverage_inclusion(coverage_summary, analysis_config)
    qc_flags = build_qc_flags(results_long)
    copied_source_figures = copy_rdtools_figures(args.input_dir, per_dataset_figures_dir)
    figure_manifest = build_figure_manifest(copied_source_figures, per_dataset_figures_dir)
    summary_stats = summarize_findings(results_for_manuscript, qc_flags)

    readme_text = build_readme(args.input_dir, output_dir, summary_stats)
    methods_snapshot_text = build_methods_snapshot(analysis_config, run_metadata, args.input_dir)
    explainer_md_text = build_rdtools_explainer_md(analysis_config, run_metadata)
    paper_update_notes_text = build_paper_update_notes(
        results_for_manuscript, qc_flags, analysis_config
    )
    complete_report_text = build_complete_report_md(
        args.input_dir,
        analysis_config,
        run_metadata,
        results_for_manuscript,
        qc_flags,
        summary_stats,
    )

    provenance = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "package_scope": "rdtools-only paper update handoff",
        "source_input_dir": str(args.input_dir),
        "source_files": {
            "rdtools_summary": str(rdtools_summary_path),
            "coverage_summary": str(coverage_summary_path),
            "run_metadata": str(run_metadata_path),
            "config": str(args.config),
        },
        "software_versions": {
            "rdtools": run_metadata.get("rdtools_version"),
            "pvlib": run_metadata.get("pvlib_version"),
            "pandas": pd.__version__,
        },
        "analysis_window": {
            "paper_year_start": analysis_config["paper_year_start"],
            "paper_year_end": analysis_config["paper_year_end"],
            "resample_frequency": analysis_config["resample_frequency"],
        },
        "rdtools_cases": analysis_config["rdtools_cases"],
        "defaults": {
            "rdtools_default_gamma_pdc": analysis_config["rdtools_default_gamma_pdc"],
            "rdtools_default_temperature_model": analysis_config[
                "rdtools_default_temperature_model"
            ],
        },
        "reference_sources": [
            {
                "id": "jordan2018",
                "title": "Robust PV Degradation Methodology and Application",
                "doi": "10.1109/JPHOTOV.2017.2779779",
            },
            {
                "id": "jordan2016",
                "title": "PV Degradation Methodology Comparison -- A Basis for a Standard",
                "doi": "10.1109/PVSC.2016.7749593",
            },
            {
                "id": "rdtools_docs",
                "title": "rdtools official documentation",
                "url": "https://rdtools.readthedocs.io/en/latest/",
            },
        ],
    }

    write_text(output_dir / "README.md", readme_text)
    write_text(output_dir / "informe_completo_rdtools.md", complete_report_text)
    write_text(output_dir / "methods_snapshot.md", methods_snapshot_text)
    write_text(output_dir / "rdtools_explainer.md", explainer_md_text)
    write_text(output_dir / "paper_update_notes.md", paper_update_notes_text)
    write_text(output_dir / "run_provenance.json", json.dumps(provenance, indent=2))
    build_complete_report_pdf(
        output_dir / "informe_completo_rdtools.pdf",
        args.input_dir,
        analysis_config,
        run_metadata,
        results_for_manuscript,
        qc_flags,
        summary_stats,
    )
    build_explainer_pdf(output_dir / "rdtools_explainer.pdf", analysis_config, run_metadata)

    # Keep a local copy of the authoritative source tables inside the package.
    rdtools_summary.to_csv(data_dir / "rdtools_summary_source.csv", index=False)
    coverage_summary.to_csv(data_dir / "coverage_summary_source.csv", index=False)

    results_long.to_csv(data_dir / "rdtools_results_long.csv", index=False)
    results_for_manuscript.to_csv(data_dir / "rdtools_results_for_manuscript.csv", index=False)
    coverage_inclusion.to_csv(data_dir / "rdtools_coverage_inclusion.csv", index=False)
    qc_flags.to_csv(data_dir / "rdtools_qc_flags.csv", index=False)
    figure_manifest.to_csv(data_dir / "rdtools_figures_manifest.csv", index=False)

    write_workbook(
        data_dir / "rdtools_package.xlsx",
        {
            "results_for_manuscript": results_for_manuscript,
            "results_long": results_long,
            "coverage_inclusion": coverage_inclusion,
            "qc_flags": qc_flags,
            "figure_manifest": figure_manifest,
        },
    )

    print("rdtools handoff package created")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()

