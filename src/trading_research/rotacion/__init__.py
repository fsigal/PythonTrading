"""Rotación y tendencia entre clases de activos (paso 4, docs/plan_paso4_rotacion_activos.md)."""
from .backtest import ejecutar_pesos
from .datos import UNIVERSO, cargar_universo, empalmar
from .senales import (ACTIVOS_ROTACION, pesos_60_40, pesos_dual_momentum, pesos_igual_peso,
                      pesos_momentum_top, pesos_tendencia, precios_fin_de_mes)

__all__ = ["ejecutar_pesos", "UNIVERSO", "cargar_universo", "empalmar", "ACTIVOS_ROTACION",
           "pesos_60_40", "pesos_dual_momentum", "pesos_igual_peso", "pesos_momentum_top",
           "pesos_tendencia", "precios_fin_de_mes"]
