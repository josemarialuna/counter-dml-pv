"""Panel diario amplio: todas las variables de cada CSV de cinco minutos.

Es descriptivo: no aplica filtros de rango fisico ni descarta filas. Calcula
cada estadistico dos veces, sobre todas las filas del dia y sobre las filas con
potencia valida (filtro 1 del pipeline enviado: Active_Power no ausente y >= 0).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

COL_POTENCIA = "Active_Power"
ESTADISTICOS = ("n", "media", "min", "max", "suma")
_FUNCIONES = {"n": "count", "media": "mean", "min": "min", "max": "max", "suma": "sum"}


def leer_csv_completo(ruta: Path) -> pd.DataFrame:
    """Lee todas las columnas del CSV, ordenado por timestamp."""
    datos = pd.read_csv(
        ruta,
        parse_dates=["timestamp"],
        low_memory=False,
        on_bad_lines="skip",
    )
    return datos.sort_values("timestamp").reset_index(drop=True)


def columnas_numericas(datos: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Devuelve (numericas, no_numericas) excluyendo `timestamp`."""
    numericas: list[str] = []
    no_numericas: list[str] = []
    for col in datos.columns:
        if col == "timestamp":
            continue
        if pd.api.types.is_numeric_dtype(datos[col]) and not pd.api.types.is_bool_dtype(datos[col]):
            numericas.append(col)
        else:
            no_numericas.append(col)
    return numericas, no_numericas


def intervalo_mediano_horas(datos: pd.DataFrame) -> float:
    """Mediana de las diferencias positivas entre marcas consecutivas, en horas.

    Igual que `pipeline.apply_qc_pipeline`; si no hay diferencias positivas, 5 min.
    """
    difs = datos["timestamp"].diff().dt.total_seconds().dropna()
    positivas = difs[difs > 0]
    return float(positivas.median() / 3600.0) if not positivas.empty else 5.0 / 60.0


def _estadisticos_por_dia(datos: pd.DataFrame, columnas: list[str], sufijo: str) -> pd.DataFrame:
    """Estadisticos diarios de `columnas`; `suma` es ausente si el dia no tiene valores."""
    grupo = datos.groupby("date")[columnas]
    partes = []
    for est in ESTADISTICOS:
        if est == "suma":
            tabla = grupo.sum(min_count=1)
        else:
            tabla = getattr(grupo, _FUNCIONES[est])()
        tabla.columns = [f"{c}__{est}{sufijo}" for c in columnas]
        partes.append(tabla)
    return pd.concat(partes, axis=1)


def construir_panel_diario(datos: pd.DataFrame, system_id: str) -> pd.DataFrame:
    """Panel diario amplio de un sistema (una fila por dia natural presente)."""
    numericas, _ = columnas_numericas(datos)
    if COL_POTENCIA not in numericas:
        raise ValueError(f"{system_id}: falta la columna numerica {COL_POTENCIA}")
    trabajo = datos[["timestamp", *numericas]].copy()
    trabajo["date"] = trabajo["timestamp"].dt.floor("D")
    potencia = trabajo[COL_POTENCIA]
    valida = potencia.notna() & (potencia >= 0)

    por_dia = trabajo.groupby("date")
    cabecera = pd.DataFrame(
        {
            "n_filas": por_dia.size(),
            "n_potencia_valida": valida.groupby(trabajo["date"]).sum().astype("int64"),
            "n_potencia_nan": potencia.isna().groupby(trabajo["date"]).sum().astype("int64"),
            "n_potencia_negativa": (potencia < 0).groupby(trabajo["date"]).sum().astype("int64"),
        }
    )
    todas = _estadisticos_por_dia(trabajo, numericas, "")
    pv = _estadisticos_por_dia(trabajo.loc[valida], numericas, "_pv").reindex(cabecera.index)
    for col in pv.columns:
        if "__n_pv" in col:
            pv[col] = pv[col].fillna(0).astype("int64")

    # Orden de columnas: por variable, primero todas las filas y luego las pv.
    orden = []
    for v in numericas:
        orden += [f"{v}__{e}" for e in ESTADISTICOS]
        orden += [f"{v}__{e}_pv" for e in ESTADISTICOS]
    cuerpo = pd.concat([todas, pv], axis=1)[orden]
    panel = pd.concat([cabecera, cuerpo], axis=1).reset_index()
    panel.insert(0, "system", system_id)
    return panel


def leer_panel(ruta: Path) -> pd.DataFrame:
    """Lee un panel diario amplio ya guardado."""
    return pd.read_csv(ruta, parse_dates=["date"], float_precision="round_trip")

