"""Pronósticos walk-forward para el candidato C02 (sección 7.3).

Para cada día t (desde la observación `ventana`), ambos modelos pronostican
h_t usando solo r[0..t-1]:
  * GARCH(1,1): parámetros estimados con las últimas `ventana` observaciones,
    reestimados cada `cada` sesiones. Entre reestimaciones se mantienen los
    parámetros y la varianza se filtra sobre la ventana móvil más reciente.
  * EWMA λ=0,94: misma ventana móvil, inicializada con la varianza muestral (n − 1, como var() de R)
    de la ventana.

Este módulo NO verifica el segmento de los datos: recibe la serie que ya pasó
por `datos.cargar_eodhd`, que es quien aplica el bloqueo.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ewma, garch

VENTANA_C02 = 1000
REESTIMACION_C02 = 21


def pronosticos_c02(
    r: pd.Series,
    ventana: int = VENTANA_C02,
    cada: int = REESTIMACION_C02,
    lam: float = ewma.LAMBDA_C02,
) -> pd.DataFrame:
    """Devuelve un DataFrame indexado por fecha con r2, h_garch, h_ewma y el
    índice de reestimación usado en cada pronóstico."""
    valores = np.asarray(r, dtype=float)
    n = valores.size
    if n <= ventana:
        raise ValueError(f"Se necesitan más de {ventana} observaciones; hay {n}.")

    filas = []
    params = None
    ultima_estimacion = None
    for t in range(ventana, n):
        win = valores[t - ventana:t]
        h1 = float(np.var(win, ddof=1))
        if params is None or (t - ultima_estimacion) >= cada:
            params = garch.estimar(win, h1=h1).parametros
            ultima_estimacion = t
        h_g = garch.varianza_condicional(win, params, h1)[-1]
        h_e = ewma.ewma_varianza(win, h0=h1, lam=lam)[-1]
        filas.append((valores[t] ** 2, h_g, h_e, ultima_estimacion))

    return pd.DataFrame(filas, index=r.index[ventana:],
                        columns=["r2", "h_garch", "h_ewma", "t_estimacion"])
