"""QLIKE y prueba unilateral de igualdad de pérdidas con HAC (sección 7.3).

QLIKE_t = log(ĥ_t) + r_t² / ĥ_t
d_t     = QLIKE_EWMA,t − QLIKE_GARCH,t
H0: E(d_t) ≤ 0   frente a   H1: E(d_t) > 0

Estadístico: t = d̄ / sqrt(Ω̂ / T), con Ω̂ la varianza de largo plazo de
Newey-West (núcleo de Bartlett). Valor p unilateral con la normal estándar.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

ALFA_C02 = 0.05


def qlike(h: np.ndarray, r2: np.ndarray) -> np.ndarray:
    h = np.asarray(h, dtype=float)
    r2 = np.asarray(r2, dtype=float)
    if h.shape != r2.shape:
        raise ValueError("h y r2 deben tener la misma forma.")
    if np.any(~np.isfinite(h)) or np.any(h <= 0):
        raise ValueError("h debe ser positivo y finito.")
    return np.log(h) + r2 / h


def rezago_newey_west(T: int) -> int:
    """Regla habitual floor(4 (T/100)^(2/9)). Pendiente de aprobación formal."""
    return int(np.floor(4 * (T / 100.0) ** (2.0 / 9.0)))


def varianza_largo_plazo(d: np.ndarray, rezagos: int) -> float:
    d = np.asarray(d, dtype=float)
    u = d - d.mean()
    T = u.size
    omega = u @ u / T
    for k in range(1, rezagos + 1):
        w = 1.0 - k / (rezagos + 1.0)
        omega += 2.0 * w * (u[k:] @ u[:-k]) / T
    return float(omega)


@dataclass(frozen=True)
class ResultadoPrueba:
    media_d: float
    estadistico: float
    valor_p: float
    rezagos: int
    T: int
    alfa: float

    @property
    def rechaza_h0(self) -> bool:
        return self.valor_p < self.alfa


def prueba_unilateral_hac(d: np.ndarray, rezagos: int | None = None,
                          alfa: float = ALFA_C02) -> ResultadoPrueba:
    d = np.asarray(d, dtype=float)
    if d.ndim != 1 or d.size < 2 or not np.all(np.isfinite(d)):
        raise ValueError("d debe ser un vector finito con al menos 2 valores.")
    T = d.size
    L = rezago_newey_west(T) if rezagos is None else int(rezagos)
    if L < 0 or L >= T:
        raise ValueError("Número de rezagos fuera de rango.")
    omega = varianza_largo_plazo(d, L)
    if omega <= 0:
        raise ValueError("Varianza de largo plazo no positiva.")
    stat = d.mean() / np.sqrt(omega / T)
    return ResultadoPrueba(float(d.mean()), float(stat), float(norm.sf(stat)),
                           L, T, alfa)
