"""Selección walk-forward anual de MAC con ventana expansiva (V2.2).

Para cada año OOS Y:
  1. Entrenamiento: todos los precios desde el inicio hasta el 31/12 de Y-1.
  2. Para cada (rápida, lenta) de la grilla se corre el backtest con costos
     sobre el entrenamiento y se calcula el Sharpe. Se elige el máximo.
  3. Esos parámetros quedan fijos durante todo el año Y.
Las exposiciones de todos los años OOS se encadenan en una sola serie y se
corre un único backtest, de modo que el costo de cambiar de parámetros entre
años queda incluido.

Supuestos sin confirmar contra R (ver docs/decisiones.md):
  * La grilla de combinaciones. La grilla por defecto reproduce las
    selecciones y métricas de V2.2; agregar rápida = 10 cambia 2021–2022.
  * Conversión diaria de rf (el 3% anual está confirmado; ver backtest.metricas).
  * El Sharpe de entrenamiento se mide desde el primer día con la media lenta
    completa (se excluye el período de calentamiento sin exposición).
  * Empates: gana la primera combinación de la grilla.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ..backtest import RF_ANUAL_DEFECTO, ejecutar, sharpe
from ..senales import senal_mac

GRILLA_DEFECTO: tuple[tuple[int, int], ...] = tuple(
    (k, l) for k in (20, 30, 40, 50, 60) for l in (100, 150, 200, 250)
)


@dataclass(frozen=True)
class SeleccionAnual:
    anio: int
    fin_entrenamiento: pd.Timestamp
    rapida: int
    lenta: int
    sharpe_entrenamiento: float


def _sharpe_entrenamiento(precios, k, l, costo_bps, slippage_bps, rf_anual):
    res = ejecutar(precios, senal_mac(precios, k, l), costo_bps, slippage_bps)
    res = res.iloc[l - 1:]  # desde que existe la media lenta
    if len(res) < 2:
        return float("-inf")
    return sharpe(res["r_estrategia"], rf_anual)


def seleccion_mac_anual(
    precios: pd.Series,
    anios_oos: list[int],
    grilla: tuple[tuple[int, int], ...] = GRILLA_DEFECTO,
    costo_bps: float = 10.0,
    slippage_bps: float = 5.0,
    rf_anual: float = RF_ANUAL_DEFECTO,
) -> tuple[pd.DataFrame, list[SeleccionAnual]]:
    """Devuelve (resultado del backtest OOS, selecciones por año)."""
    if not grilla or any(not (0 < k < l) for k, l in grilla):
        raise ValueError("Grilla inválida.")
    anios_oos = sorted(anios_oos)
    exposicion = pd.Series(0.0, index=precios.index)
    selecciones = []
    for y in anios_oos:
        fin = pd.Timestamp(f"{y - 1}-12-31")
        train = precios.loc[:fin]
        if len(train) < max(l for _, l in grilla) + 2:
            raise ValueError(f"Entrenamiento insuficiente para {y}.")
        puntajes = [(_sharpe_entrenamiento(train, k, l, costo_bps, slippage_bps,
                                           rf_anual), k, l) for k, l in grilla]
        mejor = max(puntajes, key=lambda t: t[0])  # primer máximo gana
        _, k, l = mejor
        selecciones.append(SeleccionAnual(y, train.index[-1], k, l, mejor[0]))
        hasta = precios.loc[:f"{y}-12-31"]
        s = senal_mac(hasta, k, l)
        en_y = s.index.year == y
        exposicion.loc[s.index[en_y]] = s[en_y]

    hasta = precios.loc[:f"{anios_oos[-1]}-12-31"]
    res = ejecutar(hasta, exposicion.loc[hasta.index], costo_bps, slippage_bps)
    # La exposición de Y se decide desde el cierre del último día de Y-1, así que
    # el primer retorno de Y todavía usa la decisión del año anterior (0 al inicio).
    res = res.loc[str(anios_oos[0]):]
    return res, selecciones
