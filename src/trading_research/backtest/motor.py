"""Motor de backtesting diario para un activo (sección 2: posiciones, retornos,
costos y slippage).

Convenciones:
  * `exposicion[t]` es la exposición objetivo decidida con el cierre de t.
  * La posición que gana el retorno de t es la exposición decidida en t-1:
        posicion[t] = exposicion[t-1]
  * El cambio de posición se ejecuta al cierre de t-1 y su costo se descuenta
    del retorno de t:
        turnover[t] = |posicion[t] - posicion[t-1]|
        costo[t]    = turnover[t] * (costo_bps + slippage_bps) / 10.000
        r_estrategia[t] = posicion[t] * r_activo[t] - costo[t]
  * r_activo son retornos simples del precio ajustado. Tasa libre de riesgo 0
    y efectivo sin rendimiento cuando la posición es 0.
  * La posición inicial antes del primer día es 0: entrar cuesta.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ejecutar(
    precios: pd.Series,
    exposicion: pd.Series,
    costo_bps: float = 0.0,
    slippage_bps: float = 0.0,
) -> pd.DataFrame:
    if not precios.index.equals(exposicion.index):
        raise ValueError("precios y exposicion deben tener el mismo índice.")
    if not precios.index.is_monotonic_increasing or precios.index.has_duplicates:
        raise ValueError("El índice debe ser creciente y sin duplicados.")
    if precios.isna().any() or (precios <= 0).any():
        raise ValueError("Precios faltantes o no positivos.")
    if exposicion.isna().any() or not np.all(np.isfinite(exposicion)):
        raise ValueError("Exposición faltante o no finita.")
    if costo_bps < 0 or slippage_bps < 0:
        raise ValueError("Costos y slippage deben ser no negativos.")

    r_activo = precios.pct_change()
    posicion = exposicion.shift(1)
    df = pd.DataFrame({"r_activo": r_activo, "posicion": posicion}).iloc[1:]
    previa = df["posicion"].shift(1).fillna(0.0)
    df["turnover"] = (df["posicion"] - previa).abs()
    df["costo"] = df["turnover"] * (costo_bps + slippage_bps) / 10_000.0
    df["r_estrategia"] = df["posicion"] * df["r_activo"] - df["costo"]
    df["valor"] = (1.0 + df["r_estrategia"]).cumprod()
    return df
