"""Regla V1 del paso 3 aplicada a un solo día (docs/plan_paso3_gestion_riesgo.md).

V1: volatility targeting 15% anual con EWMA λ = 0,94, tope 1 (sin
apalancamiento) y banda 0,10. El pronóstico sigue la convención de C02: la
EWMA arranca con la varianza muestral (n − 1) de la ventana de retornos
logarítmicos (hasta 1.000) y la recorre; el último valor es la varianza para
la sesión siguiente.

La ventana contiene los 100 retornos de calentamiento anteriores al
2026-10-17 (autorizados solo como insumo, ver datos/prospectivo.py) más todos
los de la muestra prospectiva, hasta 1.000. El valor inicial pesa λ^n
(0,2% con 100 retornos), así que el pronóstico es prácticamente el del backtest.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..backtest.metricas import SESIONES_ANIO
from ..volatilidad.ewma import LAMBDA_C02, ewma_varianza

ID_REGLA = "V1-paso3"
OBJETIVO = 0.15
TOPE = 1.0
BANDA = 0.10
VENTANA_MAXIMA = 1000
MIN_RETORNOS = 100


@dataclass(frozen=True)
class Decision:
    fecha_decision: str
    n_retornos: int
    peso_valor_inicial: float
    h_siguiente: float
    sigma_anual: float
    exposicion_deseada: float
    exposicion_previa: float
    exposicion: float
    accion: str


def pronostico_ewma(r_log: pd.Series) -> tuple[float, int]:
    """Varianza diaria pronosticada para la sesión siguiente a la última de r_log."""
    x = np.asarray(r_log, dtype=float)[-VENTANA_MAXIMA:]
    if x.size < MIN_RETORNOS:
        raise ValueError(f"Se necesitan al menos {MIN_RETORNOS} retornos; hay {x.size}.")
    h0 = float(np.var(x, ddof=1))
    return float(ewma_varianza(x, h0, LAMBDA_C02)[-1]), int(x.size)


def decidir(precios_ajustados: pd.Series, exposicion_previa: float | None) -> Decision:
    """Exposición a mantener desde el cierre de la última fecha de `precios_ajustados`.

    `exposicion_previa` es la exposición registrada vigente (None si es la primera
    recomendación: en ese caso se adopta la deseada, como en el backtest)."""
    p = precios_ajustados.astype(float)
    r = np.log(p).diff().dropna()
    h, n = pronostico_ewma(r)
    sigma = float(np.sqrt(SESIONES_ANIO * h))
    deseada = float(min(TOPE, OBJETIVO / sigma))
    previa = 0.0 if exposicion_previa is None else float(exposicion_previa)
    if exposicion_previa is None or abs(deseada - previa) > BANDA:
        nueva = deseada
    else:
        nueva = previa
    if nueva > previa + 1e-12:
        accion = "comprar"
    elif nueva < previa - 1e-12:
        accion = "vender"
    else:
        accion = "mantener"
    return Decision(
        fecha_decision=p.index[-1].date().isoformat(),
        n_retornos=n,
        peso_valor_inicial=float(LAMBDA_C02 ** n),
        h_siguiente=h,
        sigma_anual=sigma,
        exposicion_deseada=deseada,
        exposicion_previa=previa,
        exposicion=float(nueva),
        accion=accion,
    )
