"""Señales de sección cruzada sobre un universo amplio de acciones (paso 2).

Ver docs/plan_paso2_seccion_cruzada.md.
"""
from .backtest import Panel, ResultadoCartera, backtest_mensual, fechas_rebalanceo
from .estadistica import alfa_hac, carteras_aleatorias, sharpe_deflactado
from .senales import SENALES, momentum, momentum_ajustado, reversion, volatilidad_baja
from .universo import ReglasUniverso, elegibles

__all__ = [
    "Panel", "ResultadoCartera", "backtest_mensual", "fechas_rebalanceo",
    "alfa_hac", "carteras_aleatorias", "sharpe_deflactado",
    "SENALES", "momentum", "momentum_ajustado", "reversion", "volatilidad_baja",
    "ReglasUniverso", "elegibles",
]
