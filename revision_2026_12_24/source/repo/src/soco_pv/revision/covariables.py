"""WP5-B: covariables diarias adicionales, conjuntos de covariables y perfil de mediodía.

Lee los datos de cinco minutos (un sistema cada vez), aplica los rangos físicos fijados de antemano
(fuera de rango -> ausente solo en esa lectura) y agrega por día todas las filas. No modifica
``soco_pv.double_ml.pipeline``: lo importa.
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from soco_pv.double_ml import pipeline
from soco_pv.revision import especificacion as esp

VENTANA = esp.VENTANA  # (2011, 2021)
RANGOS = esp.RANGOS_ORIGINALES

COLS_ALICE = [
    "Global_Horizontal_Radiation", "Diffuse_Horizontal_Radiation", "Radiation_Global_Tilted",
    "Radiation_Diffuse_Tilted", "Weather_Temperature_Celsius", "Weather_Relative_Humidity",
    "Wind_Speed", "Weather_Daily_Rainfall",
]
COLS_YULARA = [
    "Global_Horizontal_Radiation", "Pyranometer_1", "Weather_Temperature_Celsius", "Wind_Speed",
    "Weather_Daily_Rainfall",
]

NOMBRES = {
    "Global_Horizontal_Radiation": "ghi",
    "Diffuse_Horizontal_Radiation": "dhi",
    "Radiation_Global_Tilted": "gti",
    "Radiation_Diffuse_Tilted": "dti",
    "Pyranometer_1": "pir",
    "Weather_Temperature_Celsius": "temp",
    "Weather_Relative_Humidity": "hum",
    "Wind_Speed": "wind",
    "Weather_Daily_Rainfall": "lluvia",
}

COVARIABLES_ALICE = [
    "ghi_mean", "temp_mean", "rainfall", "gti_mean", "dhi_mean", "dti_mean", "directa_horizontal_mean",
    "fraccion_difusa", "wind_mean", "hum_mean", "lluvia_max", "dias_desde_lluvia", "fraccion_saturacion",
    "cobertura_ghi50", "fraccion_produccion",
]
COVARIABLES_YULARA = [
    "ghi_mean", "temp_mean", "rainfall", "pir_mean", "wind_mean", "lluvia_max", "dias_desde_lluvia",
    "fraccion_saturacion", "cobertura_ghi50", "fraccion_produccion",
]

BASE = ["ghi_mean", "temp_mean", "rainfall"]
CONJUNTOS: dict[str, dict[str, Any]] = {
    "base": {"features": BASE, "sitio": "todos"},
    "viento_humedad": {"features": BASE + ["wind_mean", "hum_mean"], "sitio": "alice"},
    "viento": {"features": BASE + ["wind_mean"], "sitio": "yulara"},
    "inclinada": {"features": ["gti_mean", "temp_mean", "rainfall"], "sitio": "alice"},
    "global_y_difusa": {"features": BASE + ["dhi_mean"], "sitio": "alice"},
    "piranometro": {"features": ["pir_mean", "temp_mean", "rainfall"], "sitio": "yulara"},
    "global_y_piranometro": {"features": BASE + ["pir_mean"], "sitio": "yulara"},
    "suciedad_saturacion": {"features": BASE + ["dias_desde_lluvia", "fraccion_saturacion"], "sitio": "todos"},
    # Añadido en la revisión de la sesión principal: fraccion_saturacion se deriva de la propia potencia
    # y absorbe parte de la pérdida, así que la suciedad se evalúa también por separado.
    "suciedad": {"features": BASE + ["dias_desde_lluvia"], "sitio": "todos"},
    "operacion": {"features": BASE + ["cobertura_ghi50", "fraccion_produccion"], "sitio": "todos"},
}
CONFIGURACIONES = {"A_RF_RF": ("rf", "rf"), "B_Ridge_Ridge": ("ridge", "ridge")}
MIN_DIAS_ANIO = 200
MIN_ANIOS = 3
FACTOR_SATURACION = 0.99
UMBRAL_LLUVIA_MM = 1.0
TOPE_DIAS_LLUVIA = 365


def es_alice(system_id: str) -> bool:
    return pipeline.SYSTEMS[system_id].data_subdir != "yulara"


def conjuntos_del_sistema(system_id: str) -> list[str]:
    sitio = "alice" if es_alice(system_id) else "yulara"
    return [n for n, c in CONJUNTOS.items() if c["sitio"] in ("todos", sitio)]


# ---------------------------------------------------------------- lectura

def leer_cinco_minutos(system_id: str) -> pd.DataFrame:
    """Lee timestamp, potencia y las columnas del emplazamiento; aplica el rango físico por lectura.

    Devuelve una tabla ordenada por tiempo con columnas ``datetime``, ``power_kw`` y las de ``NOMBRES``
    (ya filtradas). Falla con ``KeyError`` si falta alguna columna de las listadas.
    """
    meta = pipeline.SYSTEMS[system_id]
    ruta = pipeline.DATA_DIR / meta.data_subdir / meta.file_name
    cabecera = pd.read_csv(ruta, nrows=0).columns.tolist()
    columnas = COLS_ALICE if es_alice(system_id) else COLS_YULARA
    faltan = [c for c in columnas + ["timestamp", "Active_Power"] if c not in cabecera]
    if faltan:
        raise KeyError(f"{system_id}: faltan columnas {faltan} en {ruta.name}")
    datos = pd.read_csv(
        ruta, usecols=["timestamp", "Active_Power"] + columnas, parse_dates=["timestamp"],
        low_memory=False, on_bad_lines="skip",
    )
    datos = datos.rename(columns={"timestamp": "datetime", "Active_Power": "power_kw", **NOMBRES})
    datos = datos.sort_values("datetime").reset_index(drop=True)
    for original in columnas:
        col = NOMBRES[original]
        lo, hi = RANGOS[original]
        x = datos[col]
        datos.loc[x.notna() & ((x < lo) | (x > hi)), col] = np.nan
    return datos


# ---------------------------------------------------------------- covariables diarias

def _dias_desde_lluvia(lluvia_max: pd.Series) -> pd.Series:
    """Días de calendario desde el último día con lluvia_max >= 1 mm (0 ese día), tope 365.

    ``lluvia_max`` está indexada por fecha. Se reindexa al calendario completo de la primera a la última
    fecha del archivo; un día sin datos no pone el contador a cero. NaN antes del primer día de lluvia.
    """
    calendario = pd.date_range(lluvia_max.index.min(), lluvia_max.index.max(), freq="D")
    m = lluvia_max.reindex(calendario)
    dia_lluvia = pd.Series(calendario.where((m >= UMBRAL_LLUVIA_MM).to_numpy()), index=calendario)
    ultimo = dia_lluvia.ffill()
    dias = (pd.Series(calendario, index=calendario) - ultimo).dt.days.astype("float64")
    return dias.clip(upper=TOPE_DIAS_LLUVIA)


def covariables_diarias(datos: pd.DataFrame, system_id: str, p995: float) -> pd.DataFrame:
    """Covariables diarias 2011-2021 de un sistema (todas las filas del día, tengan o no potencia válida)."""
    alice = es_alice(system_id)
    fecha = datos["datetime"].dt.floor("D")
    ghi = datos["ghi"]
    pot = datos["power_kw"]
    valida = pot.notna() & (pot >= 0)

    aux = pd.DataFrame({"ghi": ghi, "temp": datos["temp"], "lluvia": datos["lluvia"], "wind": datos["wind"]})
    if alice:
        aux["gti"] = datos["gti"]
        aux["dhi"] = datos["dhi"]
        aux["dti"] = datos["dti"]
        aux["hum"] = datos["hum"]
        ambas = ghi.notna() & datos["dhi"].notna()
        aux["directa"] = (ghi - datos["dhi"]).clip(lower=0).where(ambas)
        m = ambas & (ghi > 50)
        aux["dhi_sum50"] = datos["dhi"].where(m)
        aux["ghi_sum50"] = ghi.where(m)
    else:
        aux["pir"] = datos["pir"]
    g = aux.groupby(fecha)
    medias = g.mean()
    salida = pd.DataFrame(index=medias.index)
    salida["ghi_mean"] = medias["ghi"]
    salida["temp_mean"] = medias["temp"]
    salida["rainfall"] = medias["lluvia"]
    if alice:
        salida["gti_mean"] = medias["gti"]
        salida["dhi_mean"] = medias["dhi"]
        salida["dti_mean"] = medias["dti"]
        salida["directa_horizontal_mean"] = medias["directa"]
        sumas = g[["dhi_sum50", "ghi_sum50"]].sum(min_count=1)
        salida["fraccion_difusa"] = sumas["dhi_sum50"] / sumas["ghi_sum50"].where(sumas["ghi_sum50"] > 0)
        salida["hum_mean"] = medias["hum"]
    else:
        salida["pir_mean"] = medias["pir"]
    salida["wind_mean"] = medias["wind"]
    lluvia_max = g["lluvia"].max()
    salida["lluvia_max"] = lluvia_max
    salida["dias_desde_lluvia"] = _dias_desde_lluvia(lluvia_max).reindex(salida.index)

    g200 = ghi > 200
    den = (g200 & valida).groupby(fecha).sum()
    num = (g200 & valida & (pot >= FACTOR_SATURACION * p995)).groupby(fecha).sum()
    salida["fraccion_saturacion"] = (num / den.where(den > 0)).reindex(salida.index)

    salida.index.name = "date"
    salida = salida.reset_index()
    salida = salida[(salida["date"].dt.year >= VENTANA[0]) & (salida["date"].dt.year <= VENTANA[1])]
    ind = esp.leer_indicadores(system_id)[["date", "cobertura_ghi50", "fraccion_produccion"]]
    salida = salida.merge(ind, on="date", how="left")
    columnas = COVARIABLES_ALICE if alice else COVARIABLES_YULARA
    salida.insert(0, "system", system_id)
    return salida[["system", "date"] + columnas].reset_index(drop=True)


def p995_del_sistema(system_id: str) -> float:
    """Percentil 99,5 de la potencia positiva de 2011-2021 (``umbral_produccion_kw / 0.01``)."""
    ind = esp.leer_indicadores(system_id)
    return float(ind["umbral_produccion_kw"].iloc[0] / 0.01)


def comparar_con_panel(cov: pd.DataFrame, system_id: str) -> dict[str, Any]:
    """Diferencia absoluta máxima entre ghi_mean, temp_mean y rainfall recalculados y los del panel revisado."""
    panel = esp.leer_panel(system_id, "revisada")
    u = panel[["date"] + BASE].merge(cov[["date"] + BASE], on="date", how="left", suffixes=("_panel", "_nuevo"))
    fila: dict[str, Any] = {"system": system_id, "n_dias_panel": int(len(panel))}
    peor = 0.0
    for c in BASE:
        a, b = u[f"{c}_panel"], u[f"{c}_nuevo"]
        # un día presente en uno y ausente en otro es una discrepancia, no un NaN ignorable
        disc_nan = int((a.isna() != b.isna()).sum())
        d = float((a - b).abs().max()) if len(u) else float("nan")
        d = 0.0 if np.isnan(d) and disc_nan == 0 else d
        fila[f"max_dif_{c}"] = d
        fila[f"n_discrepancias_ausente_{c}"] = disc_nan
        peor = max(peor, d if not np.isnan(d) else np.inf, np.inf if disc_nan else 0.0)
    fila["max_dif"] = peor
    return fila


def cobertura_anual(cov: pd.DataFrame, system_id: str) -> pd.DataFrame:
    """Por año y covariable: % de los días del panel revisado con valor no ausente y media anual."""
    panel = esp.leer_panel(system_id, "revisada")[["date", "year"]]
    u = panel.merge(cov.drop(columns=["system"]), on="date", how="left")
    filas = []
    for anio, bloque in u.groupby("year"):
        for c in [c for c in cov.columns if c not in ("system", "date")]:
            filas.append(
                {
                    "system": system_id, "year": int(anio), "covariable": c, "n_dias_panel": int(len(bloque)),
                    "porcentaje_no_ausente": 100.0 * float(bloque[c].notna().mean()),
                    "media_anual": float(bloque[c].mean()) if bloque[c].notna().any() else np.nan,
                }
            )
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- perfil de mediodía

def hora_maxima_ghi(datos: pd.DataFrame, system_id: str) -> dict[str, Any]:
    """Hora del día (0-23) con mayor GHI media en 2011-2021."""
    anio = datos["datetime"].dt.year
    m = (anio >= VENTANA[0]) & (anio <= VENTANA[1])
    por_hora = datos.loc[m, "ghi"].groupby(datos.loc[m, "datetime"].dt.hour).mean()
    return {
        "system": system_id, "hora_maxima_ghi": int(por_hora.idxmax()), "ghi_media_hora_maxima": float(por_hora.max()),
    }


def perfil_mediodia_mensual(datos: pd.DataFrame, system_id: str, p995: float) -> pd.DataFrame:
    """Filas con 11 <= hora < 13, GHI > 600 y potencia válida, por año y mes (2011-2021)."""
    d = datos["datetime"]
    hora = d.dt.hour
    anio = d.dt.year
    valida = datos["power_kw"].notna() & (datos["power_kw"] >= 0)
    m = (hora >= 11) & (hora < 13) & (datos["ghi"] > 600) & valida & (anio >= VENTANA[0]) & (anio <= VENTANA[1])
    sel = pd.DataFrame(
        {
            "year": anio[m], "month": d.dt.month[m], "p": datos.loc[m, "power_kw"] / p995,
            "ratio": (datos.loc[m, "power_kw"] / p995) / (datos.loc[m, "ghi"] / 1000.0),
        }
    )
    sel["bajo"] = sel["p"] < 0.10
    sel["medio"] = (sel["p"] >= 0.10) & (sel["p"] < 0.60)
    g = sel.groupby(["year", "month"])
    t = pd.DataFrame(
        {
            "n": g.size(),
            "p_mediana": g["p"].median(),
            "p_p10": g["p"].quantile(0.10),
            "p_p90": g["p"].quantile(0.90),
            "fraccion_p_menor_010": g["bajo"].mean(),
            "fraccion_p_010_060": g["medio"].mean(),
            "mediana_p_sobre_ghi": g["ratio"].median(),
        }
    ).reset_index()
    t.insert(0, "p995_kw", p995)
    t.insert(0, "system", system_id)
    return t


def perfil_horario_yulara(datos: pd.DataFrame, system_id: str, p995: float, anios=(2019, 2020, 2021)) -> pd.DataFrame:
    """Por año, mes y hora: media de p (filas con potencia válida), media de GHI de esas filas y n."""
    d = datos["datetime"]
    valida = datos["power_kw"].notna() & (datos["power_kw"] >= 0)
    m = valida & d.dt.year.isin(anios)
    sel = pd.DataFrame(
        {"year": d.dt.year[m], "month": d.dt.month[m], "hora": d.dt.hour[m],
         "p": datos.loc[m, "power_kw"] / p995, "ghi": datos.loc[m, "ghi"]}
    )
    g = sel.groupby(["year", "month", "hora"])
    t = pd.DataFrame({"p_media": g["p"].mean(), "ghi_media": g["ghi"].mean(), "n": g.size()}).reset_index()
    t.insert(0, "system", system_id)
    return t


# ---------------------------------------------------------------- ajustes

def _ajustar(muestra: pd.DataFrame, features: list[str], config: str) -> dict[str, Any]:
    ly, ld = CONFIGURACIONES[config]
    return pipeline.estimar_dml(muestra, features=features, n_folds=5, n_estimators=200, learner_y=ly, learner_d=ld)


def ajustes_sistema(system_id: str, cov: pd.DataFrame, conjuntos: list[str] | None = None) -> pd.DataFrame:
    """Filas de ``conjuntos_covariables.csv`` de un sistema (todos sus conjuntos o solo los indicados)."""
    panel = esp.leer_panel(system_id, "revisada")
    # ghi_mean, temp_mean y rainfall se toman del panel revisado (idénticos a los recalculados)
    u = panel.merge(cov.drop(columns=["system"] + BASE), on="date", how="left")
    filas = []
    for nombre in conjuntos_del_sistema(system_id):
        if nombre == "base" or (conjuntos is not None and nombre not in conjuntos):
            continue
        feats = CONJUNTOS[nombre]["features"]
        necesarias = list(dict.fromkeys(BASE + feats))
        m = u.dropna(subset=necesarias + ["energy_kwh"]).copy()
        dias = m.groupby("year").size()
        validos = dias[dias >= MIN_DIAS_ANIO].index
        m = m[m["year"].isin(validos)]
        anios = ";".join(str(int(a)) for a in sorted(m["year"].unique()))
        for config in CONFIGURACIONES:
            fila: dict[str, Any] = {
                "system": system_id, "conjunto": nombre, "config": config,
                "plr_conjunto": np.nan, "plr_base_mismos_dias": np.nan, "diferencia": np.nan,
                "r2_y_conjunto": np.nan, "r2_y_base": np.nan, "r2_d_conjunto": np.nan,
                "r2_d_base": np.nan, "n_obs": 0, "anios_conservados": anios, "error": "",
            }
            if m["year"].nunique() < MIN_ANIOS:
                fila["error"] = (
                    f"menos de {MIN_ANIOS} años con >= {MIN_DIAS_ANIO} días con todas las covariables "
                    f"(días por año: {dias.to_dict()})"
                )
                filas.append(fila)
                continue
            try:
                rs = _ajustar(m, feats, config)
                rb = _ajustar(m, BASE, config)
                fila.update(
                    plr_conjunto=rs["plr_pct"], plr_base_mismos_dias=rb["plr_pct"],
                    diferencia=rs["plr_pct"] - rb["plr_pct"], r2_y_conjunto=rs["r2_nuisance_y"],
                    r2_y_base=rb["r2_nuisance_y"], r2_d_conjunto=rs["r2_nuisance_d"],
                    r2_d_base=rb["r2_nuisance_d"], n_obs=rs["n_obs"],
                )
            except Exception as exc:  # noqa: BLE001 - se anota y se sigue
                fila["error"] = f"{type(exc).__name__}: {exc}"
            filas.append(fila)
    return pd.DataFrame(filas)


def verificar_base_ridge(system_id: str) -> dict[str, Any]:
    """Conjunto base sobre el panel revisado completo con (ridge, ridge) frente a lo guardado en WP1."""
    panel = esp.leer_panel(system_id, "revisada")
    r = _ajustar(panel, BASE, "B_Ridge_Ridge")
    res = esp.leer_resultados()
    guardado = res[(res["system"] == system_id) & (res["especificacion"] == "revisada") & (res["config"] == "B_Ridge_Ridge")]
    ref = float(guardado["plr_pct"].iloc[0])
    return {
        "system": system_id, "plr_recalculado": r["plr_pct"], "plr_guardado": ref,
        "dif_relativa": abs(r["plr_pct"] - ref) / abs(ref), "coincide_rtol_1e9": bool(np.isclose(r["plr_pct"], ref, rtol=1e-9, atol=0.0)),
    }

