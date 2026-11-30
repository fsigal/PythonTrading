"""Pruebas para decidir si una cartera de sección cruzada aporta algo.

* alfa_hac: regresión r_cartera − rf = α + β (r_bench − rf) + e, con errores HAC.
* carteras_aleatorias: distribución nula del Sharpe eligiendo al azar la misma
  cantidad de acciones entre los elegibles de cada mes.
* sharpe_deflactado: probabilidad de Bailey y López de Prado (2014) de que el
  Sharpe verdadero sea positivo, corrigiendo por el número de pruebas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import kurtosis, norm, skew

from ..evaluacion.perdidas import rezago_newey_west
from .backtest import PERIODOS_ANIO, Panel, backtest_mensual

EULER = 0.5772156649015329


def alfa_hac(r: pd.Series, bench: pd.Series, rf_anual: float = 0.03) -> dict:
    rf = (1 + rf_anual) ** (1 / PERIODOS_ANIO) - 1
    y, x = r.align(bench, join="inner")
    X = sm.add_constant((x - rf).to_numpy())
    lag = rezago_newey_west(len(y))
    m = sm.OLS((y - rf).to_numpy(), X).fit(cov_type="HAC", cov_kwds={"maxlags": lag})
    return {
        "alfa_mensual": float(m.params[0]),
        "alfa_anual": float((1 + m.params[0]) ** PERIODOS_ANIO - 1),
        "t_alfa": float(m.tvalues[0]),
        "beta": float(m.params[1]),
        "rezagos_hac": lag,
        "meses": int(len(y)),
    }


def carteras_aleatorias(panel: Panel, rebalanceos: list[int], univ_por_fecha: dict,
                        tamanos: dict[int, int], n: int = 1000, semilla: int = 12345,
                        rf_anual: float = 0.03, **kw) -> np.ndarray:
    """Sharpe de `n` carteras aleatorias con `tamanos[a]` acciones en cada rebalanceo."""
    rng = np.random.default_rng(semilla)
    out = np.empty(n)
    for k in range(n):
        def sel(hasta: int, univ: pd.Index, _rng=rng) -> pd.Index:
            m = min(tamanos.get(hasta + 1, 0), len(univ))
            return pd.Index(_rng.choice(univ.to_numpy(), size=m, replace=False)) if m else pd.Index([])
        res = backtest_mensual(panel, sel, rebalanceos, univ_por_fecha, **kw)
        out[k] = res.resumen(rf_anual)["sharpe"]
    return out


def sharpe_deflactado(r: np.ndarray, n_pruebas: int, var_sharpes: float,
                      rf_anual: float = 0.03) -> dict:
    """Deflated Sharpe Ratio. Sharpe y varianza de Sharpes en unidades por período
    (mensuales, sin anualizar). `var_sharpes`: varianza entre las pruebas hechas."""
    rf = (1 + rf_anual) ** (1 / PERIODOS_ANIO) - 1
    x = np.asarray(r, dtype=float) - rf
    T = x.size
    sr = x.mean() / x.std(ddof=1)
    g3 = skew(x)
    g4 = kurtosis(x, fisher=False)
    if n_pruebas > 1:
        sr0 = np.sqrt(var_sharpes) * ((1 - EULER) * norm.ppf(1 - 1 / n_pruebas)
                                      + EULER * norm.ppf(1 - 1 / (n_pruebas * np.e)))
    else:
        sr0 = 0.0
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return {"sharpe_mensual": float(sr), "umbral_mensual": float(sr0), "psr": float(norm.cdf(z))}
