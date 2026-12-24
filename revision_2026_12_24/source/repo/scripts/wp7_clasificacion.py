"""WP7: clasificación en dos ejes (magnitud y fiabilidad) con las reglas fijadas en el plan.

Uso:
    .venv/Scripts/python.exe scripts/wp7_clasificacion.py

No reajusta nada: combina las tablas de WP1, WP2, WP3 y WP5 sobre la especificación revisada (RF/RF).

Reglas (docs/plan_revision_igpl.qmd, «Parámetros fijados de antemano»):
- Magnitud: «alarma» si la tasa es mayor o igual que el umbral (5 %/año; sensibilidad 3 y 7), «ganancia aparente»
  si es negativa, «moderada» en otro caso.
- Fiabilidad alta si se cumplen las cuatro condiciones:
  1. R² del modelo de energía >= 0,4.
  2. Variación entre especificaciones <= max(0,5 puntos, 25 % de la tasa). La variación es el rango de la tasa sobre
     la rejilla de cinco combinaciones de modelos, los tres esquemas de pliegues (RF/RF y Ridge/Ridge) y las dos
     escalas temporales (RF/RF y Ridge/Ridge), todas de WP2.
  3. El intervalo robusto (HAC, retardo de 365 días) excluye el cero.
  4. La recta se prefiere al salto de nivel (BIC, WP5).

Columna descriptiva añadida después de ver el resultado, que no entra en la regla: ``r2_modelo_completo`` =
1 − Σ ε² / Σ (Y − media)², con ε el residuo final del estimador (incluye el término del tiempo). El R² del modelo de
energía es negativo por construcción cuando la pérdida es grande, porque ese modelo no ve el tiempo.

Clasificación en la unidad común (añadida el 21 de diciembre de 2026, decisión provisional recogida en el plan, apartado
«Tasas en la unidad común» y tabla de parámetros fijados): las mismas reglas aplicadas a la tasa referida al nivel
inicial. Conversión exacta desde la unidad enviada (tasas en %/año):
    r_inicial = r_media / (1 + r_media * anos * dbar / 100),
con ``anos`` la duración de la ventana (``year_span``) y ``dbar`` la media del tiempo normalizado del panel. Se convierten
la tasa principal, las 13 variantes de WP2 (la de fecha continua con su propia duración y la media de su tiempo
normalizado) y los extremos del intervalo HAC de 365 días. Las condiciones de R², de intervalo robusto y de forma no
dependen de la unidad. Archivos nuevos (los dos antiguos no cambian):
- ``clasificacion_unidad_comun.csv``: una fila por sistema, con la clasificación en la unidad común y, al final, la de la
  tasa revisada en la unidad enviada.
- ``recuento_umbrales_unidad_comun.csv``: recuento por umbral y cambios respecto a la unidad enviada.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from soco_pv.double_ml import pipeline  # noqa: E402
from soco_pv.revision import especificacion as esp  # noqa: E402

RES = pipeline.PROJECT_ROOT / "revision_igpl" / "resultados"
SALIDA = RES / "wp7_clasificacion"
UMBRALES = (3.0, 5.0, 7.0)
R2_MIN = 0.4
VAR_ABS, VAR_REL = 0.5, 0.25
ETIQUETA_ENVIADA = {
    **{f"DS{i}": "stable" for i in (1, 2, 3, 4)},
    **{f"DS{i}": "moderate" for i in (5, 6, 12, 13, 14)},
    **{f"DS{i}": "alarm" for i in (7, 8, 10, 11, 15, 16, 18, 19, 20, 21)},
    "DS9": "no evidence", "DS17": "apparent gain",
}


def leer(ruta: Path) -> pd.DataFrame:
    return pd.read_csv(ruta, float_precision="round_trip")


def magnitud(tasa: float, umbral: float) -> str:
    if tasa < 0:
        return "ganancia aparente"
    return "alarma" if tasa >= umbral else "moderada"


def a_inicial(r, anos, dbar):
    """Convierte tasas (%/año) de la unidad enviada (energía media) a la del nivel inicial."""
    r = np.asarray(r, dtype=float)
    den = 1.0 + r * anos * dbar / 100.0
    if not np.all(den > 0):
        raise SystemExit(f"Denominador no positivo en la conversión: {den}")
    return r / den


def clasificar_unidad_comun(tabla, rev, rej, pli, esc, inter) -> None:
    uc = leer(RES / "wp6_metodos" / "tabla_unidad_comun.csv")
    uc = uc[(uc.especificacion == "revisada") & (uc.config == "A_RF_RF")].set_index("system")
    den = leer(RES / "wp2_robustez" / "denominador.csv")
    den = den[(den.especificacion == "revisada") & (den.config == "A_RF_RF")].set_index("system")
    rej = rej[rej.especificacion == "revisada"]
    pli = pli[pli.especificacion == "revisada"]
    esc = esc[esc.especificacion == "revisada"]
    filas, dif_max = [], {"principal_wp6": 0.0, "principal_denominador": 0.0}
    for s in pipeline.SYSTEMS:
        t = tabla[tabla.system == s].iloc[0]
        anos, n_obs = float(rev.loc[s, "year_span"]), rev.loc[s, "n_obs"]
        pred = esp.leer_predicciones(s, "revisada", "A_RF_RF")
        dbar = float(pred["D_normalized"].mean())
        r_ini = float(a_inicial(t.plr_revisada, anos, dbar))
        for nombre, ref in (("principal_wp6", uc.loc[s, "plr_C_inicial_todos"]),
                            ("principal_denominador", den.loc[s, "plr_nivel_inicial_ajustado"])):
            d = abs(r_ini - ref) / abs(ref)
            dif_max[nombre] = max(dif_max[nombre], d)
            if not d <= 1e-9:
                raise SystemExit(f"{s}: la conversión no coincide con {nombre}: {r_ini} frente a {ref}")
        # variantes: rejilla y pliegues comparten panel con la fila principal
        vs = []
        for nom, df in (("rejilla", rej), ("pliegues", pli)):
            d = df[df.system == s]
            if not ((d.n_obs == n_obs).all() and (d.year_span == anos).all()):
                raise SystemExit(f"{s}: n_obs o year_span de {nom} difieren de la fila principal")
            vs.extend(a_inicial(d.plr_pct.to_numpy(), anos, dbar))
        f = pred["date"]
        span_f = (f.max() - f.min()).days / 365.25
        dbar_f = float(((f - f.min()) / (f.max() - f.min())).mean())
        e = esc[esc.system == s]
        if not np.allclose(e.span_fecha.to_numpy(), span_f, rtol=1e-9, atol=0):
            raise SystemExit(f"{s}: span_fecha {e.span_fecha.tolist()} difiere de {span_f}")
        vs.extend(a_inicial(e.plr_fecha.to_numpy(), span_f, dbar_f))
        vs = np.asarray(vs)
        if len(vs) != int(t.n_variantes):
            raise SystemExit(f"{s}: {len(vs)} variantes frente a n_variantes={t.n_variantes}")
        rango_i = float(vs.max() - vs.min())
        limite_i = max(VAR_ABS, VAR_REL * abs(r_ini))
        c2 = bool(rango_i <= limite_i)
        fallos = [n for n, ok in (("R2 de energía", t.cumple_r2), ("variación entre especificaciones", c2),
                                  ("intervalo robusto", t.cumple_intervalo_robusto), ("forma", t.cumple_forma)) if not ok]
        fila = {
            "system": s, "etiqueta_enviada": t.etiqueta_enviada, "plr_enviada": t.plr_enviada,
            "plr_revisada_media": t.plr_revisada, "plr_revisada_inicial": r_ini, "anos": anos, "dbar": dbar,
            "ic_hac365_inf_inicial": float(a_inicial(t.ic_hac365_inf, anos, dbar)),
            "ic_hac365_sup_inicial": float(a_inicial(t.ic_hac365_sup, anos, dbar)),
            "r2_energia": t.r2_energia, "cumple_r2": t.cumple_r2, "r2_modelo_completo": t.r2_modelo_completo,
            "rango_especificaciones_inicial": rango_i, "limite_rango_inicial": limite_i, "n_variantes": int(t.n_variantes),
            "cumple_variacion": c2, "cumple_intervalo_robusto": t.cumple_intervalo_robusto,
            "modelo_preferido_forma": t.modelo_preferido_forma, "cumple_forma": t.cumple_forma,
            "fiabilidad": "alta" if not fallos else "baja", "condiciones_incumplidas": "; ".join(fallos),
            "plr_dias_produccion_completa_inicial": float(uc.loc[s, "plr_C_inicial_completos"]),
            "componente_disponibilidad_inicial": float(uc.loc[s, "componente_disponibilidad_inicial"]),
        }
        for u in UMBRALES:
            fila[f"magnitud_umbral_{u:g}"] = magnitud(r_ini, u)
        for u in UMBRALES:
            fila[f"magnitud_unidad_enviada_umbral_{u:g}"] = t[f"magnitud_umbral_{u:g}"]
        fila["fiabilidad_unidad_enviada"] = t.fiabilidad
        filas.append(fila)
    nueva = pd.DataFrame(filas)
    if nueva.drop(columns="condiciones_incumplidas").isna().any().any():
        raise SystemExit("Celdas vacías en clasificacion_unidad_comun.csv")
    nueva.to_csv(SALIDA / "clasificacion_unidad_comun.csv", index=False, float_format="%.17g")
    recuento = []
    for u in UMBRALES:
        m, mo = nueva[f"magnitud_umbral_{u:g}"], nueva[f"magnitud_unidad_enviada_umbral_{u:g}"]
        recuento.append({
            "umbral": u, "n_alarma": int((m == "alarma").sum()),
            "sistemas_alarma": " ".join(nueva.loc[m == "alarma", "system"]),
            "n_alarma_fiabilidad_alta": int(((m == "alarma") & (nueva.fiabilidad == "alta")).sum()),
            "n_moderada": int((m == "moderada").sum()),
            "n_moderada_fiabilidad_alta": int(((m == "moderada") & (nueva.fiabilidad == "alta")).sum()),
            "n_ganancia": int((m == "ganancia aparente").sum()),
            "n_alarma_unidad_enviada": int((mo == "alarma").sum()),
            "n_cambian_respecto_a_unidad_enviada": int((m != mo).sum()),
        })
    rec = pd.DataFrame(recuento)
    rec.to_csv(SALIDA / "recuento_umbrales_unidad_comun.csv", index=False, float_format="%.17g")
    print("\nUnidad común. Diferencia relativa máxima de la tasa principal con WP6 y con denominador.csv:", dif_max)
    print(nueva[["system", "plr_revisada_media", "plr_revisada_inicial", "ic_hac365_inf_inicial", "ic_hac365_sup_inicial",
                 "rango_especificaciones_inicial", "limite_rango_inicial", "fiabilidad", "condiciones_incumplidas",
                 "magnitud_umbral_3", "magnitud_umbral_5", "magnitud_umbral_7"]].to_string(index=False, float_format="%.4f"))
    print(rec.to_string(index=False))
    dif = nueva[(nueva.cumple_variacion != tabla.cumple_variacion.values) | (nueva.fiabilidad != tabla.fiabilidad.values)]
    print("Difieren cumple_variacion o fiabilidad:", " ".join(dif.system) if len(dif) else "ninguno")


def main() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    res = leer(RES / "wp1_auditoria" / "especificaciones" / "resultados.csv")
    rev = res[(res.especificacion == "revisada") & (res.config == "A_RF_RF")].set_index("system")
    env = res[(res.especificacion == "enviada") & (res.config == "A_RF_RF")].set_index("system")

    rej = leer(RES / "wp2_robustez" / "rejilla_modelos.csv")
    pli = leer(RES / "wp2_robustez" / "pliegues_tasas.csv")
    esc = leer(RES / "wp2_robustez" / "escala_tiempo.csv")
    variantes = pd.concat([
        rej[rej.especificacion == "revisada"][["system", "plr_pct"]],
        pli[pli.especificacion == "revisada"][["system", "plr_pct"]],
        esc[esc.especificacion == "revisada"][["system", "plr_fecha"]].rename(columns={"plr_fecha": "plr_pct"}),
    ])
    rango = variantes.groupby("system")["plr_pct"].agg(lambda x: x.max() - x.min())
    n_variantes = variantes.groupby("system").size()

    inter = leer(RES / "wp3_incertidumbre" / "resumen.csv").set_index("system")
    forma = leer(RES / "wp5_diagnostico" / "forma.csv").set_index("system")
    comp = leer(RES / "wp5_diagnostico" / "tasa_dias_completos_por_sistema.csv").set_index("system")

    filas = []
    for s in pipeline.SYSTEMS:
        tasa = float(rev.loc[s, "plr_pct"])
        limite = max(VAR_ABS, VAR_REL * abs(tasa))
        c1 = bool(rev.loc[s, "r2_nuisance_y"] >= R2_MIN)
        c2 = bool(rango[s] <= limite)
        c3 = not bool(inter.loc[s, "incluye_cero_hac365"])
        c4 = bool(forma.loc[s, "recta_preferida_al_salto"])
        fallos = [n for n, ok in (("R2 de energía", c1), ("variación entre especificaciones", c2),
                                  ("intervalo robusto", c3), ("forma", c4)) if not ok]
        pred = esp.leer_predicciones(s, "revisada", "A_RF_RF")
        y = pred["energy_kwh"].to_numpy()
        r2_completo = 1.0 - float((pred["epsilon_hat"] ** 2).sum()) / float(((y - y.mean()) ** 2).sum())
        fila = {
            "system": s, "etiqueta_enviada": ETIQUETA_ENVIADA[s], "plr_enviada": float(env.loc[s, "plr_pct"]),
            "plr_revisada": tasa,
            "ic_hac365_inf": float(inter.loc[s, "ic_hac365_inf"]), "ic_hac365_sup": float(inter.loc[s, "ic_hac365_sup"]),
            "ic_jackknife_inf": float(inter.loc[s, "ic_jackknife_inf"]), "ic_jackknife_sup": float(inter.loc[s, "ic_jackknife_sup"]),
            "r2_energia": float(rev.loc[s, "r2_nuisance_y"]), "cumple_r2": c1, "r2_modelo_completo": r2_completo,
            "rango_especificaciones": float(rango[s]), "limite_rango": limite, "n_variantes": int(n_variantes[s]), "cumple_variacion": c2,
            "cumple_intervalo_robusto": c3, "incluye_cero_jackknife": bool(inter.loc[s, "incluye_cero_jackknife"]),
            "modelo_preferido_forma": forma.loc[s, "modelo_preferido"], "cumple_forma": c4,
            "fiabilidad": "alta" if not fallos else "baja", "condiciones_incumplidas": "; ".join(fallos),
            "plr_dias_produccion_completa": float(comp.loc[s, "plr_cobertura_produccion"]),
            "componente_disponibilidad": float(comp.loc[s, "componente_disponibilidad"]),
        }
        for u in UMBRALES:
            fila[f"magnitud_umbral_{u:g}"] = magnitud(tasa, u)
            fila[f"magnitud_enviada_umbral_{u:g}"] = magnitud(float(env.loc[s, "plr_pct"]), u)
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    tabla.to_csv(SALIDA / "clasificacion.csv", index=False)

    recuento = []
    for u in UMBRALES:
        m = tabla[f"magnitud_umbral_{u:g}"]
        recuento.append({
            "umbral": u,
            "n_alarma": int((m == "alarma").sum()), "sistemas_alarma": " ".join(tabla.loc[m == "alarma", "system"]),
            "n_alarma_fiabilidad_alta": int(((m == "alarma") & (tabla.fiabilidad == "alta")).sum()),
            "n_moderada": int((m == "moderada").sum()),
            "n_moderada_fiabilidad_alta": int(((m == "moderada") & (tabla.fiabilidad == "alta")).sum()),
            "n_ganancia": int((m == "ganancia aparente").sum()),
            "n_alarma_enviada": int((tabla[f"magnitud_enviada_umbral_{u:g}"] == "alarma").sum()),
            "n_cambian_respecto_a_enviada": int((m != tabla[f"magnitud_enviada_umbral_{u:g}"]).sum()),
        })
    pd.DataFrame(recuento).to_csv(SALIDA / "recuento_umbrales.csv", index=False)
    cols = ["system", "etiqueta_enviada", "plr_revisada", "magnitud_umbral_5", "fiabilidad", "condiciones_incumplidas",
            "r2_energia", "r2_modelo_completo", "rango_especificaciones", "limite_rango", "plr_dias_produccion_completa"]
    print(tabla[cols].round(2).to_string(index=False))
    print(pd.DataFrame(recuento).to_string(index=False))
    clasificar_unidad_comun(tabla, rev, rej, pli, esc, inter)


if __name__ == "__main__":
    main()

