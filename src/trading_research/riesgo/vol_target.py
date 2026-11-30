"""Volatility targeting sobre un activo (paso 3, docs/plan_paso3_gestion_riesgo.md).

Convención temporal: `h_siguiente[t]` es la varianza diaria pronosticada para
t+1 con retornos hasta t. La exposición decidida al cierre de t gana el retorno
de t+1 (lo aplica `backtest.ejecutar`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from ..backtest import ejecutar
from ..backtest.metricas import SESIONES_ANIO, rf_diaria, sharpe

EULER = 0.5772156649015329


def exposicion_vol_target(h_siguiente: pd.Series, objetivo: float = 0.15,
                          tope: float = 1.0, banda: float = 0.10) -> pd.Series:
    """w* = min(tope, objetivo / √(252 h)); solo se cambia si |w* − w| > banda."""
    h = np.asarray(h_siguiente, dtype=float)
    if not np.all(np.isfinite(h)) or np.any(h <= 0):
        raise ValueError("h debe ser positiva y finita.")
    if objetivo <= 0 or tope <= 0 or banda < 0:
        raise ValueError("Parámetros inválidos.")
    deseada = np.minimum(tope, objetivo / np.sqrt(SESIONES_ANIO * h))
    w = np.empty_like(deseada)
    actual = 0.0
    for i, d in enumerate(deseada):
        if i == 0 or abs(d - actual) > banda:
            actual = d
        w[i] = actual
    return pd.Series(w, index=h_siguiente.index, name="exposicion")


def ejecutar_vol_target(precios: pd.Series, exposicion: pd.Series, costo_bps: float,
                        slippage_bps: float, financiacion_anual: float = 0.035) -> pd.DataFrame:
    """Motor estándar más el costo de financiar la parte apalancada (w > 1)."""
    df = ejecutar(precios, exposicion, costo_bps, slippage_bps)
    apalancado = (df["posicion"] - 1.0).clip(lower=0.0)
    df["financiacion"] = apalancado * rf_diaria(financiacion_anual)
    df["r_estrategia"] = df["r_estrategia"] - df["financiacion"]
    df["valor"] = (1.0 + df["r_estrategia"]).cumprod()
    return df


def bootstrap_diferencia_sharpe(r_a: np.ndarray, r_b: np.ndarray, bloque: int = 20,
                                n: int = 5000, semilla: int = 20261130,
                                rf_anual: float = 0.03) -> dict:
    """Bootstrap circular por bloques, pareado, de Sharpe(a) − Sharpe(b)."""
    a = np.asarray(r_a, float)
    b = np.asarray(r_b, float)
    if a.size != b.size:
        raise ValueError("Series de distinto largo.")
    T = a.size
    rng = np.random.default_rng(semilla)
    k = int(np.ceil(T / bloque))
    dif = np.empty(n)
    for i in range(n):
        inicios = rng.integers(0, T, size=k)
        idx = ((inicios[:, None] + np.arange(bloque)[None, :]) % T).ravel()[:T]
        dif[i] = sharpe(a[idx], rf_anual) - sharpe(b[idx], rf_anual)
    obs = sharpe(a, rf_anual) - sharpe(b, rf_anual)
    return {
        "diferencia": float(obs),
        "ic90": [float(np.quantile(dif, 0.05)), float(np.quantile(dif, 0.95))],
        "prob_bootstrap_menor_o_igual_0": float(np.mean(dif <= 0)),
    }


def sharpe_deflactado_diario(r: np.ndarray, n_pruebas: int, var_sharpes: float,
                             rf_anual: float = 0.03) -> dict:
    """Deflated Sharpe Ratio (Bailey y López de Prado 2014) con retornos diarios.
    `var_sharpes`: varianza de los Sharpe diarios (sin anualizar) entre pruebas."""
    x = np.asarray(r, float) - rf_diaria(rf_anual)
    T = x.size
    sr = x.mean() / x.std(ddof=1)
    g3, g4 = skew(x), kurtosis(x, fisher=False)
    sr0 = 0.0
    if n_pruebas > 1:
        sr0 = np.sqrt(var_sharpes) * ((1 - EULER) * norm.ppf(1 - 1 / n_pruebas)
                                      + EULER * norm.ppf(1 - 1 / (n_pruebas * np.e)))
    z = (sr - sr0) * np.sqrt(T - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr**2)
    return {"sharpe_anual": float(sr * np.sqrt(SESIONES_ANIO)),
            "umbral_anual": float(sr0 * np.sqrt(SESIONES_ANIO)),
            "dsr": float(norm.cdf(z)), "n_pruebas": n_pruebas}
