"""WP3: intervalos de incertidumbre alternativos para la tasa de deriva (HAC, remuestreo por bloques, exclusión de un año).

No modifica ``soco_pv.double_ml.pipeline``: usa ``pipeline.theta_to_plr`` y, para la exclusión de un año,
``base.ejecutar_configuracion``. Las definiciones están cerradas en el encargo del WP3.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from soco_pv.double_ml import pipeline

Z95 = 1.96
LONGITUD_BLOQUE = 90
N_REPETICIONES = 999
SEMILLA = 42


def calendario(fechas: pd.Series) -> tuple[np.ndarray, int]:
    """Posición (0..n_cal-1) de cada fecha de la muestra en el calendario completo, y n_cal."""
    f = pd.DatetimeIndex(pd.to_datetime(fechas)).normalize()
    pos = (f - f.min()).days.to_numpy(dtype=int)
    return pos, int(pos.max()) + 1


def psi_calendario(fechas: pd.Series, d_tilde: np.ndarray, epsilon: np.ndarray) -> np.ndarray:
    """Contribución diaria psi_t = D~_t * eps_t en el calendario completo (0 en los días ausentes)."""
    pos, n_cal = calendario(fechas)
    psi = np.zeros(n_cal)
    psi[pos] = np.asarray(d_tilde, dtype=float) * np.asarray(epsilon, dtype=float)
    return psi


def s_bartlett(psi: np.ndarray, retardos: int) -> float:
    """S = gamma_0 + 2 * sum_{l=1..L} (1 - l/(L+1)) * gamma_l, con gamma_l = sum_t psi_t psi_{t-l} (sin centrar)."""
    s = float(np.dot(psi, psi))
    for l in range(1, retardos + 1):
        s += 2.0 * (1.0 - l / (retardos + 1.0)) * float(np.dot(psi[l:], psi[:-l]))
    return s


def retardo_automatico(n_cal: int) -> int:
    return int(4.0 * (n_cal / 100.0) ** (2.0 / 9.0))


def se_hac(psi: np.ndarray, sum_d2: float, retardos: int) -> float:
    return math.sqrt(s_bartlett(psi, retardos)) / sum_d2


def se_nominal(d_tilde: np.ndarray, epsilon: np.ndarray) -> float:
    d = np.asarray(d_tilde, dtype=float)
    return float(math.sqrt(np.sum((d * np.asarray(epsilon, dtype=float)) ** 2)) / np.sum(d ** 2))


def plr_desde_theta(theta, mean_energy: float, year_span: float):
    return pipeline.theta_to_plr(theta, mean_energy=mean_energy, year_span=year_span)


def intervalo_plr(theta: float, se: float, mean_energy: float, year_span: float) -> tuple[float, float]:
    """Intervalo theta +- 1,96 se convertido a tasa (los extremos se intercambian)."""
    a = plr_desde_theta(theta - Z95 * se, mean_energy, year_span)
    b = plr_desde_theta(theta + Z95 * se, mean_energy, year_span)
    return float(min(a, b)), float(max(a, b))


def remuestreo_bloques(
    fechas: pd.Series,
    y_tilde: np.ndarray,
    d_tilde: np.ndarray,
    mean_energy: float,
    year_span: float,
    n_rep: int = N_REPETICIONES,
    longitud: int = LONGITUD_BLOQUE,
    semilla: int = SEMILLA,
) -> dict[str, float]:
    """Remuestreo por bloques móviles de pares (Y~, D~) con los modelos auxiliares fijos."""
    rng = np.random.default_rng(semilla)
    pos, n_cal = calendario(fechas)
    dy = np.zeros(n_cal)
    dd = np.zeros(n_cal)
    dy[pos] = np.asarray(d_tilde, dtype=float) * np.asarray(y_tilde, dtype=float)
    dd[pos] = np.asarray(d_tilde, dtype=float) ** 2
    n_bloques = math.ceil(n_cal / longitud)
    desplaz = np.arange(longitud)
    thetas = np.empty(n_rep)
    for r in range(n_rep):
        inicios = rng.integers(0, n_cal - longitud + 1, size=n_bloques)
        idx = (inicios[:, None] + desplaz[None, :]).ravel()[:n_cal]
        thetas[r] = dy[idx].sum() / dd[idx].sum()
    tasas = plr_desde_theta(thetas, mean_energy, year_span)
    return {
        "sd_theta": float(np.std(thetas, ddof=1)),
        "inf": float(np.percentile(tasas, 2.5)),
        "sup": float(np.percentile(tasas, 97.5)),
    }


def jackknife_anios(tasa_completa: float, tasas: np.ndarray) -> dict[str, float]:
    """Jackknife por años: se = sqrt((G-1)/G * sum (p_g - media)^2); intervalo = tasa +- t_{0,975;G-1} se."""
    p = np.asarray(tasas, dtype=float)
    g = len(p)
    se = math.sqrt((g - 1) / g * float(np.sum((p - p.mean()) ** 2)))
    t = float(stats.t.ppf(0.975, g - 1))
    return {"se": se, "inf": tasa_completa - t * se, "sup": tasa_completa + t * se, "g": g}

