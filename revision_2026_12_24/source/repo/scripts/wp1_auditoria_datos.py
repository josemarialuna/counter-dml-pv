"""WP1-A (parte 1): inventario fuera de rango, paneles de las especificaciones filtrada y revisada, indicadores y cobertura.

Uso:
    .venv/Scripts/python.exe scripts/wp1_auditoria_datos.py [--sistemas DS1 DS15 ...] [--salida CARPETA]

Lee cada CSV de cinco minutos (un sistema cada vez), no modifica ``pipeline.py`` ni lo de WP0.
Después hay que ejecutar ``scripts/wp1_especificaciones.py`` (ajustes DML y tablas conjuntas).
"""
from __future__ import annotations

import argparse
import gc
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
from soco_pv.revision import base, especificacion as esp  # noqa: E402

COLS_PIPELINE = list(pipeline.RAW_COLUMN_MAP.keys())


def leer_ancho(meta: pipeline.SystemMeta) -> tuple[pd.DataFrame, list[str]]:
    """Lee timestamp, potencia y todas las columnas con rango físico presentes.

    Aplica los mismos parámetros de lectura y el mismo orden que ``pipeline.load_system_raw``.
    Devuelve (tabla con nombres del pipeline para las 5 columnas y originales para el resto,
    lista de columnas inventariadas con su nombre en la tabla).
    """
    ruta = pipeline.DATA_DIR / meta.data_subdir / meta.file_name
    cabecera = pd.read_csv(ruta, nrows=0).columns.tolist()
    inventariadas = [c for c in esp.RANGOS_ORIGINALES if c in cabecera]
    usar = list(dict.fromkeys(COLS_PIPELINE + inventariadas))
    datos = pd.read_csv(ruta, usecols=usar, parse_dates=["timestamp"], low_memory=False, on_bad_lines="skip")
    datos = datos.rename(columns=pipeline.RAW_COLUMN_MAP)
    datos = datos.sort_values("datetime").reset_index(drop=True)
    nombres = [pipeline.RAW_COLUMN_MAP.get(c, c) for c in inventariadas]
    return datos, nombres


def inventario_sistema(ancho: pd.DataFrame, nombres: list[str], system_id: str, muestra: pd.DatetimeIndex):
    """Devuelve (filas por día, resumen por variable, cobertura por variable y año)."""
    fecha = ancho["datetime"].dt.floor("D")
    anio = ancho["datetime"].dt.year
    valida = ancho["power_kw"].notna() & (ancho["power_kw"] >= 0)
    dias, resumen, cobertura = [], [], []
    for col in nombres:
        original = next((o for o, n in pipeline.RAW_COLUMN_MAP.items() if n == col), col)
        rango = esp.RANGOS_ORIGINALES[original]
        x = ancho[col]
        bajo = x < rango[0]
        sobre = x > rango[1]
        fuera = bajo | sobre
        aux = pd.DataFrame(
            {"nn": x.notna(), "bajo": bajo, "sobre": sobre, "fuera_pv": fuera & valida, "x": x}
        )
        g = aux.groupby(fecha)
        d = pd.DataFrame(
            {
                "n_lecturas": g["nn"].sum().astype("int64"),
                "n_bajo": g["bajo"].sum().astype("int64"),
                "n_sobre": g["sobre"].sum().astype("int64"),
                "minimo_dia": g["x"].min(),
                "maximo_dia": g["x"].max(),
                "n_fuera_potencia_valida": g["fuera_pv"].sum().astype("int64"),
            }
        )
        d = d[(d["n_bajo"] + d["n_sobre"]) > 0].copy()
        d.index.name = "date"
        d = d.reset_index()
        d.insert(0, "variable", original)
        d.insert(0, "system", system_id)
        d["en_muestra_enviada"] = d["date"].isin(muestra)
        dias.append(d)

        top = x[fuera].value_counts().head(5)
        resumen.append(
            {
                "system": system_id,
                "subcarpeta": pipeline.SYSTEMS[system_id].data_subdir,
                "variable": original,
                "rango_min": rango[0],
                "rango_max": rango[1],
                "n_lecturas_no_ausentes": int(x.notna().sum()),
                "n_fuera_rango": int(fuera.sum()),
                "dias_afectados": int(len(d)),
                "dias_afectados_muestra_enviada": int(d["en_muestra_enviada"].sum()),
                "dias_afectados_potencia_valida_muestra_enviada": int(
                    (d["en_muestra_enviada"] & (d["n_fuera_potencia_valida"] > 0)).sum()
                ),
                "primera_fecha": d["date"].min() if len(d) else pd.NaT,
                "ultima_fecha": d["date"].max() if len(d) else pd.NaT,
                "top5_valores": "|".join(f"{v!r}:{int(n)}" for v, n in top.items()),
            }
        )

        sel = (anio >= esp.VENTANA[0]) & (anio <= esp.VENTANA[1])
        sub = pd.DataFrame({"anio": anio[sel], "nn": aux.loc[sel, "nn"], "fuera": fuera[sel]})
        gy = sub.groupby("anio")
        c = pd.DataFrame(
            {
                "filas": gy.size(),
                "lecturas_no_ausentes": gy["nn"].sum().astype("int64"),
            }
        )
        c["lecturas_en_rango"] = c["lecturas_no_ausentes"] - gy["fuera"].sum().astype("int64")
        c.index.name = "year"
        c = c.reset_index()
        c.insert(0, "variable", original)
        c.insert(0, "system", system_id)
        cobertura.append(c)
    return pd.concat(dias, ignore_index=True), pd.DataFrame(resumen), pd.concat(cobertura, ignore_index=True)


def resumen_anual(ind: pd.DataFrame, system_id: str, muestra: pd.DatetimeIndex) -> pd.DataFrame:
    ind = ind.copy()
    ind["year"] = ind["date"].dt.year
    ind["en_muestra"] = ind["date"].isin(muestra)
    filas = []
    for year, g in ind.groupby("year"):
        m = g[g["en_muestra"]]
        fila = {
            "system": system_id,
            "year": int(year),
            "n_dias": int(len(g)),
            "n_dias_muestra_enviada": int(len(m)),
        }
        for etiqueta, sub in (("todos", g), ("muestra", m)):
            for nombre, col in (("cobertura_completa", "cobertura_completa"), ("produccion_completa", "produccion_completa")):
                fila[f"pct_{nombre}_{etiqueta}"] = float(sub[col].mean() * 100.0) if len(sub) else np.nan
            for col in ("fraccion_filas", "cobertura_ghi50", "fraccion_produccion"):
                fila[f"media_{col}_{etiqueta}"] = float(sub[col].mean()) if len(sub) else np.nan
        filas.append(fila)
    return pd.DataFrame(filas)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sistemas", nargs="+", default=None)
    ap.add_argument("--salida", default=str(esp.CARPETA_WP1))
    ap.add_argument("--sin-comparar-carga", action="store_true",
                    help="No comparar la lectura ancha con pipeline.load_system_raw (más rápido)")
    args = ap.parse_args()

    sistemas = args.sistemas or sorted(pipeline.SYSTEMS, key=pipeline.system_sort_key)
    for s in sistemas:
        if s not in pipeline.SYSTEMS:
            raise SystemExit(f"Sistema desconocido: {s}")
    salida = Path(args.salida)
    for sub in ("filtrada/panel_diario", "revisada/panel_diario", "especificaciones/paneles", "indicadores_diarios"):
        (salida / sub).mkdir(parents=True, exist_ok=True)

    inv_dias, inv_res, cobertura, anual, filtradas, verif, medias = [], [], [], [], [], [], []
    t0 = time.time()
    for s in sistemas:
        ts = time.time()
        meta = pipeline.SYSTEMS[s]
        print(f"[{s}] leyendo...", flush=True)
        muestra = esp.leer_muestra_enviada(s)
        ancho, nombres = leer_ancho(meta)
        cols_raw = set(pipeline.RAW_COLUMN_MAP.values())
        raw = ancho[[c for c in ancho.columns if c in cols_raw]].copy()

        fila_ver = {"system": s}
        if not args.sin_comparar_carga:
            ref = pipeline.load_system_raw(meta)
            try:
                pd.testing.assert_frame_equal(raw, ref)
                fila_ver["lectura_ancha_igual_load_system_raw"] = True
            except AssertionError as e:
                fila_ver["lectura_ancha_igual_load_system_raw"] = False
                print(f"[{s}] ATENCION: la lectura ancha difiere de load_system_raw: {e}", flush=True)
            raw = ref  # la especificación se aplica sobre la salida literal de load_system_raw
            del ref

        # Equivalencia de construir_panel(200) con apply_qc_pipeline sobre los datos sin filtrar.
        p_orig, a_orig = pipeline.apply_qc_pipeline(raw, s)
        p_nuevo, a_nuevo = esp.construir_panel(raw, s, 200)
        try:
            pd.testing.assert_frame_equal(p_orig, p_nuevo)
            ok_panel = a_orig == a_nuevo
        except AssertionError:
            ok_panel = False
        fila_ver["construir_panel_200_igual_apply_qc_pipeline"] = bool(ok_panel)
        del p_orig, p_nuevo

        dias, res, cob = inventario_sistema(ancho, nombres, s, muestra)
        inv_dias.append(dias)
        inv_res.append(res)
        cobertura.append(cob)

        filtrado, recuento = esp.filtrar_lecturas(raw)
        for col, v in recuento.items():
            filtradas.append({"system": s, "variable": col, **v})

        # Paneles de las especificaciones filtrada y revisada, variante de lluvia y umbrales de mínimo de días.
        panel_filtrada, _ = esp.construir_panel(filtrado, s, 200, "potencia_valida")
        panel, audit = esp.construir_panel(filtrado, s, 200, "todas_filas")
        panel_filtrada.to_csv(salida / "filtrada" / "panel_diario" / f"{s}.csv", index=False)
        panel.to_csv(salida / "revisada" / "panel_diario" / f"{s}.csv", index=False)
        esp.aplicar_variante(panel, filtrado, "revisada_lluvia_max").to_csv(
            salida / "especificaciones" / "paneles" / f"{s}__revisada_lluvia_max.csv", index=False
        )
        for umbral in esp.UMBRALES_MIN_DIAS:
            p_u, _ = esp.construir_panel(filtrado, s, umbral, "todas_filas")
            p_u.to_csv(salida / "especificaciones" / "paneles" / f"{s}__min{umbral}.csv", index=False)

        # Control: ninguna media diaria fuera de rango en los paneles filtrado y revisado.
        nombres_panel = {"ghi_wm2": "ghi_mean", "temp_c": "temp_mean", "rainfall_mm": "rainfall"}
        fila_ver["dias_panel_filtrada"] = int(len(panel_filtrada))
        fila_ver["dias_panel_revisada"] = int(len(panel))
        for etiqueta, p in (("filtrada", panel_filtrada), ("revisada", panel)):
            malas = 0
            for col, rango in esp.RANGOS_PIPELINE.items():
                v = p[nombres_panel[col]].dropna()
                malas += int(((v < rango[0]) | (v > rango[1])).sum())
            fila_ver[f"medias_diarias_fuera_de_rango_panel_{etiqueta}"] = malas
        verif.append(fila_ver)

        # Media anual de la meteorología en las tres especificaciones (días de cada panel).
        p_env, _ = pipeline.apply_qc_pipeline(raw, s)
        validas = raw["power_kw"].notna() & (raw["power_kw"] >= 0)
        filas_validas = validas.groupby(raw["datetime"].dt.floor("D")).sum()
        tabla = None
        for nombre_esp, p in (("enviada", p_env), ("filtrada", panel_filtrada), ("revisada", panel)):
            p = p[(p["year"] >= esp.VENTANA[0]) & (p["year"] <= esp.VENTANA[1])].copy()
            p["filas_validas"] = p["date"].map(filas_validas).to_numpy()
            g = p.groupby("year").agg(
                n_dias=("date", "size"), ghi_mean=("ghi_mean", "mean"), temp_mean=("temp_mean", "mean"),
                rainfall=("rainfall", "mean"), filas_potencia_valida_por_dia=("filas_validas", "mean"),
            ).add_prefix(f"{nombre_esp}__")
            tabla = g if tabla is None else tabla.join(g, how="outer")
        tabla.insert(0, "system", s)
        medias.append(tabla.reset_index())
        del p_env, panel_filtrada

        ind, p995 = esp.indicadores_diarios(filtrado)
        ind.insert(0, "system", s)
        ind.to_csv(salida / "indicadores_diarios" / f"{s}.csv", index=False)
        anual.append(resumen_anual(ind, s, muestra))

        del ancho, raw, filtrado, panel, ind
        gc.collect()
        print(f"[{s}] listo en {time.time() - ts:.0f} s (P99,5 potencia = {p995:.6g})", flush=True)

    pd.concat(inv_dias, ignore_index=True).to_csv(salida / "inventario_fuera_de_rango.csv", index=False)
    pd.concat(inv_res, ignore_index=True).to_csv(salida / "inventario_resumen.csv", index=False)
    pd.concat(cobertura, ignore_index=True).to_csv(salida / "cobertura_meteorologia.csv", index=False)
    pd.concat(anual, ignore_index=True).to_csv(salida / "indicadores_resumen_anual.csv", index=False)
    pd.DataFrame(filtradas).to_csv(salida / "especificaciones" / "lecturas_filtradas.csv", index=False)
    pd.concat(medias, ignore_index=True).to_csv(salida / "media_meteorologia_anual.csv", index=False)
    pd.DataFrame(verif).to_csv(salida / "verificacion_equivalencia.csv", index=False)
    print(pd.DataFrame(verif).to_string())
    print(f"Tiempo total: {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()

