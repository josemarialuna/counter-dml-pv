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
"""
from __future__ import annotations

import sys
from pathlib import Path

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


if __name__ == "__main__":
    main()
