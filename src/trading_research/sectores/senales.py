"""Pesos objetivo mensuales para sectores.

Las funciones reciben precios de fin de mes (índice = última sesión del mes) y
devuelven pesos con la fecha de DECISIÓN. `diferir_una_sesion` los pasa a la
sesión siguiente, que es cuando se ejecutan (al cierre), según el plan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .datos import SECTORES

NOMBRES = list(SECTORES)


def pesos_momentum_sectorial(pm: pd.DataFrame, meses: int, salto: int, top: int = 3,
                             sectores: list[str] = NOMBRES) -> pd.DataFrame:
    """Los `top` sectores con mayor retorno de t − meses a t − salto, 1/top cada uno."""
    if salto >= meses:
        raise ValueError("salto debe ser menor que meses.")
    s = pm[sectores]
    puntaje = s.shift(salto) / s.shift(meses) - 1
    w = pd.DataFrame(0.0, index=pm.index, columns=sectores)
    for t in pm.index:
        p = puntaje.loc[t]
        if p.isna().any():
            w.loc[t] = np.nan
            continue
        # Empate: gana el primero en orden alfabético (orden estable).
        elegidos = sorted(sectores, key=lambda a: (-p[a], sectores.index(a)))[:top]
        w.loc[t, elegidos] = 1.0 / top
    return w


def pesos_igual_peso(pm: pd.DataFrame, sectores: list[str] = NOMBRES) -> pd.DataFrame:
    return pd.DataFrame(1.0 / len(sectores), index=pm.index, columns=sectores)


def pesos_aleatorios(pm: pd.DataFrame, rng: np.random.Generator, top: int = 3,
                     sectores: list[str] = NOMBRES) -> pd.DataFrame:
    w = np.zeros((len(pm), len(sectores)))
    for i in range(len(pm)):
        w[i, rng.choice(len(sectores), size=top, replace=False)] = 1.0 / top
    return pd.DataFrame(w, index=pm.index, columns=sectores)


def diferir_una_sesion(w: pd.DataFrame, calendario: pd.DatetimeIndex) -> pd.DataFrame:
    """Reindexa cada decisión a la sesión siguiente del calendario (ejecución t+1)."""
    pos = calendario.get_indexer(w.index)
    if (pos < 0).any():
        raise ValueError("Fechas de decisión fuera del calendario.")
    ok = pos + 1 < len(calendario)
    out = w.loc[ok].copy()
    out.index = calendario[pos[ok] + 1]
    return out
