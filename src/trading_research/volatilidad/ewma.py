"""Benchmark EWMA (sección 7.2): h_{t+1} = λ h_t + (1 - λ) r_t²,  λ = 0,94."""
from __future__ import annotations

import numpy as np
from scipy.signal import lfilter

LAMBDA_C02 = 0.94


def ewma_varianza(r: np.ndarray, h0: float, lam: float = LAMBDA_C02) -> np.ndarray:
    """Devuelve h de largo len(r) + 1.

    h[0] = h0 es la varianza para la primera observación; h[t+1] usa r[0..t].
    El último elemento es el pronóstico fuera de muestra para el día siguiente.
    """
    r = np.asarray(r, dtype=float)
    if not (0.0 < lam < 1.0):
        raise ValueError("λ debe estar en (0, 1).")
    if not (np.isfinite(h0) and h0 > 0):
        raise ValueError("h0 debe ser positivo y finito.")
    if not np.all(np.isfinite(r)):
        raise ValueError("r contiene valores no finitos.")
    x = (1.0 - lam) * r**2
    resto = lfilter([1.0], [1.0, -lam], x, zi=[lam * h0])[0]
    return np.concatenate([[h0], resto])
