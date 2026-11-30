"""Métricas financieras (sección 3.3).

Convenciones (a confirmar contra R, ver docs/decisiones.md):
  * 252 sesiones por año.
  * CAGR geométrico: (Π(1+r))^(252/n) − 1.
  * Volatilidad: desvío estándar muestral (n − 1) × √252.
  * Sharpe: √252 · media(r − rf_d) / desvío(r − rf_d), con
    rf_d = (1 + rf_anual)^(1/252) − 1. rf_anual = 3% constante (confirmado por
    el usuario); la conversión a diaria es inferida y reproduce exactamente los
    Sharpe de V2.2.
  * Sortino: √252 · media(r − rf_d) / √(mean(min(r − rf_d, 0)²)).
  * Calmar: CAGR / |drawdown máximo|.
  * Turnover anual: suma del turnover diario × 252 / n.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SESIONES_ANIO = 252
RF_ANUAL_DEFECTO = 0.03


def rf_diaria(rf_anual: float) -> float:
    return (1.0 + rf_anual) ** (1.0 / SESIONES_ANIO) - 1.0


def _validar(r: pd.Series) -> np.ndarray:
    x = np.asarray(r, dtype=float)
    if x.size < 2 or not np.all(np.isfinite(x)):
        raise ValueError("Se requieren al menos 2 retornos finitos.")
    if np.any(x <= -1):
        raise ValueError("Hay retornos ≤ −100%.")
    return x


def retorno_acumulado(r) -> float:
    return float(np.prod(1.0 + _validar(r)) - 1.0)


def cagr(r) -> float:
    x = _validar(r)
    return float(np.prod(1.0 + x) ** (SESIONES_ANIO / x.size) - 1.0)


def volatilidad_anual(r) -> float:
    return float(np.std(_validar(r), ddof=1) * np.sqrt(SESIONES_ANIO))


def sharpe(r, rf_anual: float = RF_ANUAL_DEFECTO) -> float:
    x = _validar(r) - rf_diaria(rf_anual)
    sd = np.std(x, ddof=1)
    return float(np.mean(x) / sd * np.sqrt(SESIONES_ANIO)) if sd > 0 else float("nan")


def sortino(r, rf_anual: float = RF_ANUAL_DEFECTO) -> float:
    x = _validar(r) - rf_diaria(rf_anual)
    dd = np.sqrt(np.mean(np.minimum(x, 0.0) ** 2))
    return float(np.mean(x) / dd * np.sqrt(SESIONES_ANIO)) if dd > 0 else float("nan")


def drawdown(r) -> np.ndarray:
    valor = np.cumprod(1.0 + _validar(r))
    pico = np.maximum.accumulate(np.concatenate([[1.0], valor]))[1:]
    return valor / pico - 1.0


def drawdown_maximo(r) -> float:
    return float(drawdown(r).min())


def calmar(r) -> float:
    mdd = drawdown_maximo(r)
    return cagr(r) / abs(mdd) if mdd < 0 else float("nan")


def resumen(resultado: pd.DataFrame, rf_anual: float = RF_ANUAL_DEFECTO) -> dict:
    """Métricas de un DataFrame devuelto por backtest.ejecutar."""
    r = resultado["r_estrategia"]
    return {
        "desde": str(resultado.index.min().date()),
        "hasta": str(resultado.index.max().date()),
        "sesiones": int(len(r)),
        "retorno_acumulado": retorno_acumulado(r),
        "cagr": cagr(r),
        "volatilidad": volatilidad_anual(r),
        "sharpe": sharpe(r, rf_anual),
        "sortino": sortino(r, rf_anual),
        "rf_anual": rf_anual,
        "calmar": calmar(r),
        "drawdown_maximo": drawdown_maximo(r),
        "exposicion_media": float(resultado["posicion"].mean()),
        "turnover_anual": float(resultado["turnover"].sum() * SESIONES_ANIO / len(r)),
        "costos_totales": float(resultado["costo"].sum()),
    }
