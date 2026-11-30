"""GARCH(1,1) gaussiano estimado por máxima verosimilitud (secciones 7.2 y 9).

Implementación escrita desde la especificación matemática del documento,
sin reutilizar el código en R.

    h_{t+1} = ω + α r_t² + β h_t,   ω > 0, α, β ≥ 0, α + β < 1

Verosimilitud negativa (con constante):
    NLL = ½ Σ_t [ log(2π) + log h_t + r_t² / h_t ]

Parametrización sin restricciones usada por el optimizador:
    ω = exp(θ₀),  s = logística(θ₁),  a = logística(θ₂),  α = s·a,  β = s·(1 − a)
garantiza ω > 0, α, β > 0 y α + β = s < 1. Los bordes α = 0 o β = 0 solo se
alcanzan en el límite (riesgo conocido, ver docs/decisiones.md).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter
from scipy.special import expit, logit

LOG_2PI = float(np.log(2.0 * np.pi))

# Contrato de optimización (V12.41B): máximo de iteraciones y tres puntos
# iniciales fijos. Los puntos son elección de esta implementación, expresados
# como (α, β); ω se fija para que la varianza incondicional iguale a h1.
MAX_ITER = 2500
GTOL = 1e-8
PUNTOS_INICIALES_AB: tuple[tuple[float, float], ...] = (
    (0.05, 0.90),
    (0.10, 0.85),
    (0.03, 0.95),
)


class EstimacionFallidaError(RuntimeError):
    """El optimizador no convergió según el contrato."""


@dataclass(frozen=True)
class ParametrosGarch:
    omega: float
    alpha: float
    beta: float

    @property
    def persistencia(self) -> float:
        return self.alpha + self.beta

    def validar(self) -> None:
        if not (self.omega > 0 and self.alpha >= 0 and self.beta >= 0
                and self.persistencia < 1):
            raise ValueError(f"Parámetros fuera del dominio: {self}")


@dataclass
class ResultadoGarch:
    parametros: ParametrosGarch
    nll: float
    h1: float
    n: int
    corridas: list[dict] = field(default_factory=list)

    @property
    def dispersion_objetivo(self) -> float:
        """Diferencia máxima de NLL entre los puntos iniciales que convergieron."""
        vals = [c["nll"] for c in self.corridas if c["convergio"]]
        return float(max(vals) - min(vals)) if vals else float("nan")


def _validar_serie(r: np.ndarray) -> np.ndarray:
    r = np.asarray(r, dtype=float)
    if r.ndim != 1 or r.size < 10:
        raise ValueError("r debe ser un vector con al menos 10 observaciones.")
    if not np.all(np.isfinite(r)):
        raise ValueError("r contiene valores no finitos.")
    if np.all(r == 0):
        raise ValueError("r es idénticamente cero.")
    return r


def varianza_condicional(r: np.ndarray, p: ParametrosGarch, h1: float) -> np.ndarray:
    """Devuelve h de largo len(r) + 1: h[0] = h1, h[t+1] = ω + α r[t]² + β h[t].

    El último elemento es el pronóstico a un paso fuera de muestra.
    """
    p.validar()
    if not (np.isfinite(h1) and h1 > 0):
        raise ValueError("h1 debe ser positivo y finito.")
    x = p.omega + p.alpha * np.asarray(r, dtype=float) ** 2
    resto = lfilter([1.0], [1.0, -p.beta], x, zi=[p.beta * h1])[0]
    return np.concatenate([[h1], resto])


def nll(r: np.ndarray, p: ParametrosGarch, h1: float) -> float:
    h = varianza_condicional(r, p, h1)[:-1]
    return 0.5 * float(np.sum(LOG_2PI + np.log(h) + r**2 / h))


def _desde_theta(theta: np.ndarray) -> ParametrosGarch:
    s = expit(theta[1])
    a = expit(theta[2])
    return ParametrosGarch(float(np.exp(theta[0])), float(s * a), float(s * (1 - a)))


def _a_theta(p: ParametrosGarch) -> np.ndarray:
    s = p.persistencia
    return np.array([np.log(p.omega), logit(s), logit(p.alpha / s)])


def estimar(
    r: np.ndarray,
    h1: float | None = None,
    puntos_iniciales: tuple[tuple[float, float], ...] = PUNTOS_INICIALES_AB,
    max_iter: int = MAX_ITER,
    gtol: float = GTOL,
) -> ResultadoGarch:
    """Estima GARCH(1,1) por MV gaussiana con BFGS desde varios puntos iniciales.

    h1: varianza asignada a la primera observación. Si es None se usa la
        varianza muestral de r con n − 1, como var() de R. Para la réplica sintética V12.39 debe
        pasarse h1 = 1e-4.
    Fail-closed: si ningún punto inicial converge, lanza EstimacionFallidaError.
    """
    r = _validar_serie(r)
    if h1 is None:
        h1 = float(np.var(r, ddof=1))
    if max_iter < 1:
        raise ValueError("max_iter debe ser positivo.")

    def objetivo(theta: np.ndarray) -> float:
        p = _desde_theta(theta)
        if not (p.omega > 0 and p.persistencia < 1 and p.alpha > 0 and p.beta > 0):
            return np.inf
        v = nll(r, p, h1)
        return v if np.isfinite(v) else np.inf

    corridas = []
    for a0, b0 in puntos_iniciales:
        p0 = ParametrosGarch(h1 * (1 - a0 - b0), a0, b0)
        res = minimize(objetivo, _a_theta(p0), method="BFGS",
                       options={"maxiter": max_iter, "gtol": gtol})
        # status 2 = pérdida de precisión: se acepta si el gradiente es pequeño.
        grad_ok = np.all(np.isfinite(res.jac)) and np.max(np.abs(res.jac)) < 1e-3
        convergio = bool(np.isfinite(res.fun) and res.nit < max_iter
                         and (res.success or (res.status == 2 and grad_ok)))
        corridas.append({
            "inicio": (a0, b0), "convergio": convergio, "nll": float(res.fun),
            "iteraciones": int(res.nit), "mensaje": str(res.message),
            "parametros": _desde_theta(res.x),
        })

    ok = [c for c in corridas if c["convergio"]]
    if not ok:
        raise EstimacionFallidaError(
            "Ningún punto inicial convergió: "
            + "; ".join(f"{c['inicio']}: {c['mensaje']}" for c in corridas)
        )
    mejor = min(ok, key=lambda c: c["nll"])
    return ResultadoGarch(mejor["parametros"], mejor["nll"], h1, r.size, corridas)
