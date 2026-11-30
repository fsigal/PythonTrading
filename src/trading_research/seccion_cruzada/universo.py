"""Elegibilidad mensual del universo, solo con información disponible a la fecha.

Todas las funciones reciben `hasta`: la posición (entera) de la última sesión
cuya información se puede usar. Nada posterior a `hasta` entra en el cálculo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ReglasUniverso:
    precio_minimo: float = 5.0
    ventana_liquidez: int = 63
    top_liquidez: int | None = 1000
    historia_minima: int = 252


def elegibles(
    precio_ajustado: pd.DataFrame,
    precio_bruto: pd.DataFrame,
    volumen: pd.DataFrame,
    hasta: int,
    reglas: ReglasUniverso = ReglasUniverso(),
) -> pd.Index:
    """Tickers elegibles con datos hasta la sesión `hasta` (inclusive).

    * Cotiza en `hasta` y tiene al menos `historia_minima` precios válidos antes.
    * Precio sin ajustar ≥ `precio_minimo` (el ajustado por dividendos distorsiona
      el nivel de precio en el pasado).
    * Volumen en dólares mediano de `ventana_liquidez` sesiones dentro de los
      `top_liquidez` mayores.
    """
    if hasta < 0:
        return pd.Index([])
    ini_hist = max(0, hasta - reglas.historia_minima + 1)
    hist = precio_ajustado.iloc[ini_hist : hasta + 1]
    ok = hist.notna().sum() >= reglas.historia_minima
    ok &= precio_bruto.iloc[hasta] >= reglas.precio_minimo
    ok &= precio_ajustado.iloc[hasta].notna()

    ini_liq = max(0, hasta - reglas.ventana_liquidez + 1)
    dolares = (precio_bruto.iloc[ini_liq : hasta + 1] * volumen.iloc[ini_liq : hasta + 1])
    liquidez = dolares.median(skipna=True).where(ok)
    liquidez = liquidez[liquidez > 0].dropna()
    if reglas.top_liquidez is not None:
        liquidez = liquidez.nlargest(reglas.top_liquidez)
    return pd.Index(sorted(liquidez.index))
