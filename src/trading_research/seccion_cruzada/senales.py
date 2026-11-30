"""Señales de sección cruzada. Mayor puntaje = más atractiva.

Cada función recibe precios ajustados (sesiones × tickers) y `hasta`, la posición
de la última sesión utilizable, y devuelve una Serie de puntajes (NaN = sin
datos suficientes). Un mes se aproxima con 21 sesiones.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SESIONES_MES = 21


def _precio(p: pd.DataFrame, pos: int) -> pd.Series:
    if pos < 0:
        return pd.Series(np.nan, index=p.columns)
    return p.iloc[pos]


def momentum(p: pd.DataFrame, hasta: int, meses: int = 12, salto: int = 1) -> pd.Series:
    """Retorno desde t − meses hasta t − salto (en meses de 21 sesiones)."""
    if salto >= meses:
        raise ValueError("salto debe ser menor que meses.")
    fin = _precio(p, hasta - salto * SESIONES_MES)
    ini = _precio(p, hasta - meses * SESIONES_MES)
    return fin / ini - 1.0


def _volatilidad(p: pd.DataFrame, hasta: int, ventana: int) -> pd.Series:
    ini = hasta - ventana
    if ini < 0:
        return pd.Series(np.nan, index=p.columns)
    r = p.iloc[ini : hasta + 1].pct_change(fill_method=None).iloc[1:]
    vol = r.std(ddof=1)
    # Exige al menos 90% de la ventana con datos.
    return vol.where(r.notna().sum() >= 0.9 * ventana)


def volatilidad_baja(p: pd.DataFrame, hasta: int, ventana: int = 252) -> pd.Series:
    return -_volatilidad(p, hasta, ventana)


def momentum_ajustado(p: pd.DataFrame, hasta: int, meses: int = 12, salto: int = 1,
                      ventana: int = 252) -> pd.Series:
    vol = _volatilidad(p, hasta, ventana)
    return momentum(p, hasta, meses, salto) / vol.where(vol > 0)


def reversion(p: pd.DataFrame, hasta: int, meses: int = 1) -> pd.Series:
    return -momentum(p, hasta, meses=meses, salto=0)


SENALES = {
    "H1_momentum": momentum,
    "H2_volatilidad_baja": volatilidad_baja,
    "H3_momentum_ajustado": momentum_ajustado,
    "H4_reversion": reversion,
}
