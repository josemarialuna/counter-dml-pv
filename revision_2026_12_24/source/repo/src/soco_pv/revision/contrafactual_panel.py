"""Contrafactual del congreso (SOCO 2025) aplicado a un panel diario cualquiera.

Repite el algoritmo de ``soco_pv.counterfactual.analysis.run_counterfactual_analysis`` con
``counterfactual_eval_mode = "all_other_years"``, sin leer los datos de cinco minutos ni dibujar figuras, para poder
aplicarlo sobre los mismos días que DML y la regresión (panel revisado) y sobre las series simuladas:

1. Años válidos: los que tienen al menos ``min_dias`` días en el panel (300 en el congreso).
2. Por cada año válido se entrena un bosque (300 árboles, semilla 42) de la energía diaria sobre las covariables, solo
   con los días de ese año, y se predice cada uno de los demás años válidos.
3. Por año de entrenamiento se promedia, entre los años predichos, la energía anual predicha.
4. Se ajusta una recta a esas medias frente al año de entrenamiento. Tasa = pendiente / valor de la recta en el primer
   año de entrenamiento. Aquí se devuelve como pérdida positiva.

``agregacion="suma"`` es el algoritmo del congreso (energía anual = suma de los días del año predicho).
``agregacion="media"`` es una variante de sensibilidad: usa la media diaria predicha de cada año, para que el resultado
no dependa del número de días que tiene cada año.

El modelo de un año solo depende de los días de ese año. Por eso ``predicciones_cruzadas`` se calcula una vez y
``tasa_contrafactual`` obtiene de ella la tasa para cualquier subconjunto de años y cualquier agregación.

No modifica el código del congreso ni ``soco_pv.double_ml.pipeline``. Con la tabla diaria de la corrida del congreso
reproduce ``loss_rate_pct_per_year`` de los 21 sistemas (diferencia relativa máxima de 4e-16).
"""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from soco_pv.double_ml import pipeline

N_ARBOLES = 300
SEMILLA = 42
MIN_DIAS = 300
AGREGACIONES = {"suma": "predicted_sum_kwh", "media": "predicted_mean_kwh"}


def dias_por_anio(panel: pd.DataFrame, features: list[str] | None = None) -> dict[int, int]:
    """Días con energía, año y covariables presentes, por año."""
    features = list(features or pipeline.FEATURES)
    datos = panel.dropna(subset=features + ["energy_kwh", "year"])
    return {int(a): int(n) for a, n in datos.groupby("year").size().items()}


def predicciones_cruzadas(
    panel: pd.DataFrame, features: list[str] | None = None, min_dias: int = MIN_DIAS, n_jobs: int = -1
) -> pd.DataFrame:
    """Una fila por (año de entrenamiento, año predicho) con la suma y la media diaria de la energía predicha."""
    features = list(features or pipeline.FEATURES)
    datos = panel.dropna(subset=features + ["energy_kwh", "year"])
    anios = [a for a, n in dias_por_anio(panel, features).items() if n >= min_dias]
    por_anio = {a: datos[datos["year"] == a] for a in anios}
    filas = []
    for entrena in anios:
        modelo = RandomForestRegressor(n_estimators=N_ARBOLES, random_state=SEMILLA, n_jobs=n_jobs)
        modelo.fit(por_anio[entrena][features], por_anio[entrena]["energy_kwh"])
        for evalua in anios:
            if evalua == entrena:
                continue
            pred = modelo.predict(por_anio[evalua][features])
            filas.append({
                "train_year": entrena, "eval_year": evalua, "n_days": int(len(pred)),
                "predicted_sum_kwh": float(np.sum(pred)), "predicted_mean_kwh": float(np.mean(pred)),
            })
    return pd.DataFrame(filas, columns=["train_year", "eval_year", "n_days", "predicted_sum_kwh", "predicted_mean_kwh"])


def tasa_contrafactual(predicciones: pd.DataFrame, anios: list[int], agregacion: str = "suma") -> dict[str, Any]:
    """Tasa (%/año, pérdida positiva) con los años indicados, que deben estar todos en ``predicciones``."""
    if agregacion not in AGREGACIONES:
        raise ValueError(f"Agregación desconocida: {agregacion}")
    anios = sorted(int(a) for a in anios)
    if len(anios) < 2:
        raise ValueError(f"Hacen falta al menos dos años: {anios}")
    faltan = set(anios) - set(predicciones["train_year"].tolist())
    if faltan:
        raise ValueError(f"Años sin predicciones: {sorted(faltan)}")
    sub = predicciones[predicciones["train_year"].isin(anios) & predicciones["eval_year"].isin(anios)]
    envolvente = sub.groupby("train_year")[AGREGACIONES[agregacion]].mean()
    x = envolvente.index.to_numpy(dtype=float)
    y = envolvente.to_numpy(dtype=float)
    pendiente, ordenada = np.polyfit(x - float(x.min()), y, 1)
    return {
        "tasa": float(-100.0 * pendiente / ordenada), "pendiente": float(pendiente), "nivel_inicial": float(ordenada),
        "anios": anios, "agregacion": agregacion,
    }


def contrafactual_panel(
    panel: pd.DataFrame,
    features: list[str] | None = None,
    min_dias: int = MIN_DIAS,
    agregacion: str = "suma",
    n_jobs: int = -1,
) -> dict[str, Any]:
    """Contrafactual completo de un panel con ``energy_kwh``, ``year`` y las covariables."""
    dias = dias_por_anio(panel, features)
    anios = [a for a, n in dias.items() if n >= min_dias]
    if len(anios) < 2:
        raise ValueError(f"Menos de dos años con al menos {min_dias} días: {dias}")
    pred = predicciones_cruzadas(panel, features, min_dias, n_jobs)
    res = tasa_contrafactual(pred, anios, agregacion)
    res.update(min_dias=int(min_dias), dias_por_anio=dias, predicciones=pred)
    return res

