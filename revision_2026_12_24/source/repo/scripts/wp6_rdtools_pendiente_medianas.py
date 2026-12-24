"""WP6: recta sobre las medianas anuales de la serie normalizada de RdTools (descriptivo, exploratorio).

Uso:
    .venv/Scripts/python.exe scripts/wp6_rdtools_pendiente_medianas.py

Lee ``revision_igpl/resultados/wp6_metodos/rdtools_intervalos/descriptivos_anuales.csv`` (de
``scripts/wp6_rdtools_intervalos.py``) y escribe ``pendiente_medianas.csv`` en la misma carpeta. Por sistema y caso
ajusta por mínimos cuadrados una recta a la mediana anual del rendimiento normalizado diario frente al año. Tasa =
-100 * pendiente / valor de la recta en el primer año (pérdida positiva, %/año, misma referencia que RdTools y que la
tasa sobre el nivel inicial). Se da con todos los años y sin el primero, que suele ser parcial.

No es un parámetro fijado de antemano: se añadió el 21 de diciembre de 2026 después de ver los descriptivos, para
separar el efecto del estimador de RdTools (mediana de cambios interanuales) del de su normalización y sus filtros.
No sustituye a ninguna tasa.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CARPETA = Path(__file__).resolve().parents[1] / "revision_igpl" / "resultados" / "wp6_metodos" / "rdtools_intervalos"


def tasa_recta(anos: np.ndarray, medianas: np.ndarray) -> float:
    pendiente, nivel = np.polyfit(anos - anos.min(), medianas, 1)
    return float(-100.0 * pendiente / nivel)


def main() -> None:
    d = pd.read_csv(CARPETA / "descriptivos_anuales.csv", float_precision="round_trip")
    iv = pd.read_csv(CARPETA / "intervalos.csv", float_precision="round_trip").set_index(["system", "caso"])
    filas = []
    for (s, caso), g in d.groupby(["system", "caso"], sort=False):
        g = g.sort_values("ano")
        x, y = g["ano"].to_numpy(dtype=float), g["mediana_normalizado"].to_numpy(dtype=float)
        filas.append({
            "system": s, "caso": caso, "n_anos": int(len(g)), "primer_ano": int(x[0]),
            "dias_primer_ano": int(g["n_dias_validos"].iloc[0]),
            "anos_sin_pares": " ".join(str(int(a)) for a in g.loc[g["n_yoy"] == 0, "ano"]),
            "tasa_rdtools": float(iv.loc[(s, caso), "tasa"]),
            "tasa_recta_medianas": tasa_recta(x, y),
            "tasa_recta_medianas_sin_primer_ano": tasa_recta(x[1:], y[1:]) if len(g) >= 3 else np.nan,
            "mediana_primer_ano": float(y[0]), "mediana_ultimo_ano": float(y[-1]),
        })
    out = pd.DataFrame(filas)
    out.to_csv(CARPETA / "pendiente_medianas.csv", index=False, float_format="%.17g")
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

