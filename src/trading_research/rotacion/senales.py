"""Pesos objetivo mensuales (decididos al cierre del último día hábil del mes).

Cada función recibe precios de fin de mes (una fila por mes, índice = último
día hábil) y devuelve pesos objetivo con las mismas fechas. Las filas sin
historia suficiente quedan en NaN y no se operan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ACTIVOS_ROTACION = ["SPY", "EFA", "EEM", "IEF", "VNQ", "GLD", "GSG"]
REFUGIO = "SHY"


def precios_fin_de_mes(px: pd.DataFrame) -> pd.DataFrame:
    """Último precio de cada mes, indexado por la última sesión del mes."""
    ultimo = px.index.to_series().groupby(px.index.to_period("M")).max()
    return px.loc[ultimo.to_numpy()]


def _vacio(pm: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(0.0, index=pm.index, columns=pm.columns)


def pesos_dual_momentum(pm: pd.DataFrame) -> pd.DataFrame:
    """H1: el mejor de SPY/EFA a 12 meses si supera a SHY; si no, IEF."""
    r12 = pm / pm.shift(12) - 1
    w = _vacio(pm)
    for t in pm.index:
        x = r12.loc[t, ["SPY", "EFA", "SHY", "IEF"]]
        if x.isna().any():
            w.loc[t] = np.nan
            continue
        mejor = "SPY" if x["SPY"] >= x["EFA"] else "EFA"
        w.loc[t, mejor if x[mejor] > x["SHY"] else "IEF"] = 1.0
    return w


def pesos_tendencia(pm: pd.DataFrame, activos=ACTIVOS_ROTACION, meses: int = 10) -> pd.DataFrame:
    """H2: 1/n por activo si su precio supera la media de `meses` meses; si no, a SHY."""
    sma = pm[activos].rolling(meses, min_periods=meses).mean()
    arriba = pm[activos] > sma
    w = _vacio(pm)
    n = len(activos)
    w[activos] = arriba.astype(float) / n
    w[REFUGIO] = (~arriba).sum(axis=1) / n
    falta = sma.isna().any(axis=1) | pm[REFUGIO].isna()
    w.loc[falta] = np.nan
    return w


def pesos_momentum_top(pm: pd.DataFrame, activos=ACTIVOS_ROTACION, top: int = 3,
                       horizontes=(1, 3, 6, 12)) -> pd.DataFrame:
    """H3: top `top` por promedio de retornos; el elegido que no supera a SHY a 12 meses cede su parte a SHY."""
    puntaje = sum(pm[activos] / pm[activos].shift(h) - 1 for h in horizontes) / len(horizontes)
    r12 = pm / pm.shift(12) - 1
    w = _vacio(pm)
    for t in pm.index:
        p = puntaje.loc[t]
        if p.isna().any() or r12.loc[t, activos + [REFUGIO]].isna().any():
            w.loc[t] = np.nan
            continue
        # Orden estable: en empate gana el que aparece primero en `activos`.
        elegidos = sorted(activos, key=lambda a: (-p[a], activos.index(a)))[:top]
        for a in elegidos:
            destino = a if r12.loc[t, a] > r12.loc[t, REFUGIO] else REFUGIO
            w.loc[t, destino] += 1.0 / top
    return w


def pesos_fijos(pm: pd.DataFrame, pesos: dict[str, float]) -> pd.DataFrame:
    w = _vacio(pm)
    for a, x in pesos.items():
        w[a] = x
    w.loc[pm[list(pesos)].isna().any(axis=1)] = np.nan
    return w


def pesos_60_40(pm: pd.DataFrame) -> pd.DataFrame:
    return pesos_fijos(pm, {"SPY": 0.6, "IEF": 0.4})


def pesos_igual_peso(pm: pd.DataFrame, activos=ACTIVOS_ROTACION) -> pd.DataFrame:
    return pesos_fijos(pm, {a: 1.0 / len(activos) for a in activos})
