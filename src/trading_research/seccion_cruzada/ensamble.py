"""Ensamble multifactor con pesos iguales (paso 9, docs/plan_paso9_ensamble.md).

Reglas fijas del plan:
  * Cuatro factores, mayor = mejor: valor (B1, EBIT/EV), rentabilidad (B2, ganancia
    bruta/activos), momentum 12-1 (H1 del paso 2) y baja volatilidad 252 sesiones
    (H2 del paso 2).
  * Rango percentil de cada factor entre los elegibles no financieros con los
    cuatro factores válidos; puntaje = promedio simple de los cuatro rangos.
  * Quintil superior del puntaje, equiponderado, solo largos.
"""
from __future__ import annotations

from typing import Callable

import pandas as pd

from .senales import momentum, volatilidad_baja

FACTORES = ("valor", "rentabilidad", "momentum", "baja_vol")


def tabla_factores(senales_balance: pd.DataFrame, precio_ajustado: pd.DataFrame,
                   hasta: int) -> pd.DataFrame:
    """Los cuatro factores por ticker con información hasta la sesión `hasta`."""
    cols = precio_ajustado.columns
    sb = senales_balance.reindex(cols)
    return pd.DataFrame({
        "valor": sb["B1"],
        "rentabilidad": sb["B2"],
        "momentum": momentum(precio_ajustado, hasta, meses=12, salto=1),
        "baja_vol": volatilidad_baja(precio_ajustado, hasta, ventana=252),
    }, index=cols)


def puntaje_ensamble(factores: pd.DataFrame, univ: pd.Index,
                     columnas: tuple[str, ...] = FACTORES) -> pd.Series:
    """Promedio de rangos percentiles entre los tickers de `univ` con todos los
    factores de `columnas` válidos."""
    f = factores.reindex(univ)[list(columnas)].dropna()
    if f.empty:
        return pd.Series(dtype=float)
    return f.rank(pct=True).mean(axis=1)


def armar_selector(factores_por_hasta: dict[int, pd.DataFrame], excluidas: set[str],
                   fraccion: float = 0.2, columnas: tuple[str, ...] = FACTORES,
                   registro: list | None = None) -> Callable[[int, pd.Index], pd.Index]:
    """Quintil superior del puntaje entre los elegibles no financieros. Con una sola
    columna es el factor solo (diagnóstico)."""

    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        base = pd.Index([x for x in univ if x not in excluidas])
        p = puntaje_ensamble(factores_por_hasta[hasta], base, columnas)
        if registro is not None:
            registro.append({"hasta": hasta, "elegibles": len(base), "con_senal": len(p)})
        if p.empty:
            return pd.Index([])
        k = max(1, int(round(fraccion * len(p))))
        orden = p.sort_index().sort_values(ascending=False, kind="mergesort")
        return pd.Index(orden.index[:k])

    return seleccionar
