"""Métricas financieras (sección 3.3).

Convenciones (a confirmar contra R, ver docs/decisiones.md):
  * 252 sesiones por año.
  * CAGR geométrico: (Π(1+r))^(252/n) − 1.
  * Volatilidad: desvío estándar muestral (n − 1) × √252.
  * Sharpe: media diaria en exceso / desvío diario × √252; tasa libre de
    riesgo 0 por defecto (parámetro rf_anual).
  * Sortino: media diaria × 252 / (√(mean(min(r,0)²)) × √252), umbral 0.
  * Calmar: CAGR / |drawdown máximo|.
  * Turnover anual: suma del turnover diario × 252 / n.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SESIONES_ANIO = 252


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


def sharpe(r, rf_anual: float = 0.0) -> float:
    """rf_anual se descuenta como rf_anual / 252 por sesión."""
    x = _validar(r) - rf_anual / SESIONES_ANIO
    sd = np.std(x, ddof=1)
    return float(np.mean(x) / sd * np.sqrt(SESIONES_ANIO)) if sd > 0 else float("nan")


def sortino(r, rf_anual: float = 0.0) -> float:
    x = _validar(r) - rf_anual / SESIONES_ANIO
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


def resumen(resultado: pd.DataFrame) -> dict:
    """Métricas de un DataFrame devuelto por backtest.ejecutar."""
    r = resultado["r_estrategia"]
    return {
        "desde": str(resultado.index.min().date()),
        "hasta": str(resultado.index.max().date()),
        "sesiones": int(len(r)),
        "retorno_acumulado": retorno_acumulado(r),
        "cagr": cagr(r),
        "volatilidad": volatilidad_anual(r),
        "sharpe": sharpe(r),
        "sortino": sortino(r),
        "calmar": calmar(r),
        "drawdown_maximo": drawdown_maximo(r),
        "exposicion_media": float(resultado["posicion"].mean()),
        "turnover_anual": float(resultado["turnover"].sum() * SESIONES_ANIO / len(r)),
        "costos_totales": float(resultado["costo"].sum()),
    }
