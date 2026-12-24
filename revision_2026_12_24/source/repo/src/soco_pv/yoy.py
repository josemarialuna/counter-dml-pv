from __future__ import annotations

import pandas as pd


def year_on_year_loss_pct(daily: pd.DataFrame) -> float:
    """Return the median loss between consecutive retained years in the IGPL baseline."""
    annual = daily.groupby("year", as_index=False)["energy_kwh"].sum()
    changes = annual["energy_kwh"].pct_change().dropna() * -100.0
    return float(changes.median()) if not changes.empty else float("nan")

