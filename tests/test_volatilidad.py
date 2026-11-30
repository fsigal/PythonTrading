"""Réplica independiente de la validación sintética V12.39 / V12.41B.

Valores de referencia de R, tomados del documento del proyecto (sección 9.3):
  ω = 1,2472e-6, α = 0,069329, β = 0,917756, persistencia 0,987084,
  NLL ≈ −5.250,1393.
Las tolerancias usadas aquí son provisionales: el documento indica que las
tolerancias formales aún no están aprobadas (V12.43A).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trading_research.volatilidad import (
    EstimacionFallidaError,
    ParametrosGarch,
    estimar,
    ewma_varianza,
    nll,
    pronosticos_c02,
    varianza_condicional,
)

FIX = Path(__file__).parent / "fixtures" / "synthetic_series_V12_39.csv"
VERDAD = ParametrosGarch(2e-6, 0.08, 0.90)
H1_SINTETICO = 1e-4
REF_R = {"omega": 1.2472e-6, "alpha": 0.069329, "beta": 0.917756,
         "persistencia": 0.987084, "nll": -5250.1393}


@pytest.fixture(scope="module")
def sint():
    return pd.read_csv(FIX)


@pytest.fixture(scope="module")
def ajuste(sint):
    return estimar(sint["synthetic_log_return"].to_numpy(), h1=H1_SINTETICO)


def test_serie_sintetica_es_coherente(sint):
    assert len(sint) == 1600
    assert (sint["generator"] == "SYNTHETIC_GARCH11").all()
    r = sint["synthetic_log_return"].to_numpy()
    h = sint["true_conditional_variance"].to_numpy()
    np.testing.assert_allclose(r, np.sqrt(h) * sint["innovation"], rtol=1e-12)
    # La recursión propia reproduce la varianza verdadera del generador.
    np.testing.assert_allclose(varianza_condicional(r, VERDAD, H1_SINTETICO)[:-1],
                               h, rtol=1e-10)


def test_todos_los_puntos_iniciales_convergen(ajuste):
    assert len(ajuste.corridas) == 3
    assert all(c["convergio"] for c in ajuste.corridas)
    assert ajuste.dispersion_objetivo < 1e-6


def test_coincide_con_r(ajuste):
    p = ajuste.parametros
    assert ajuste.nll == pytest.approx(REF_R["nll"], abs=1e-4)
    assert p.omega == pytest.approx(REF_R["omega"], rel=1e-4)
    assert p.alpha == pytest.approx(REF_R["alpha"], abs=1e-5)
    assert p.beta == pytest.approx(REF_R["beta"], abs=1e-5)
    assert p.persistencia == pytest.approx(REF_R["persistencia"], abs=1e-5)


def test_repetibilidad_exacta(sint, ajuste):
    otra = estimar(sint["synthetic_log_return"].to_numpy(), h1=H1_SINTETICO)
    assert otra.parametros == ajuste.parametros
    assert otra.nll == ajuste.nll


def test_perturbaciones_de_inicio(sint, ajuste):
    r = sint["synthetic_log_return"].to_numpy()
    inicios = [(a, b) for a in (0.02, 0.07, 0.15) for b in (0.80, 0.88, 0.94)
               if a + b < 0.99]
    res = estimar(r, h1=H1_SINTETICO, puntos_iniciales=tuple(inicios))
    assert all(c["convergio"] for c in res.corridas)
    assert max(abs(c["nll"] - ajuste.nll) for c in res.corridas) < 1e-5


@pytest.mark.parametrize("r", [
    np.array([0.01] * 5),
    np.zeros(100),
    np.array([0.01, np.nan] * 50),
    np.array([0.01, np.inf] * 50),
    np.ones((10, 10)),
])
def test_entradas_invalidas(r):
    with pytest.raises(ValueError):
        estimar(r)


@pytest.mark.parametrize("p", [
    ParametrosGarch(0.0, 0.1, 0.8),
    ParametrosGarch(1e-6, -0.1, 0.8),
    ParametrosGarch(1e-6, 0.1, -0.8),
    ParametrosGarch(1e-6, 0.3, 0.7),
])
def test_parametros_fuera_de_dominio(p):
    with pytest.raises(ValueError):
        varianza_condicional(np.ones(20) * 0.01, p, 1e-4)


def test_limite_de_iteraciones_es_rechazado(sint):
    with pytest.raises(EstimacionFallidaError):
        estimar(sint["synthetic_log_return"].to_numpy(), h1=H1_SINTETICO, max_iter=2)


def test_nll_formula_directa():
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, 50)
    p = ParametrosGarch(1e-6, 0.05, 0.9)
    h = np.empty(50)
    h[0] = 1e-4
    for t in range(1, 50):
        h[t] = p.omega + p.alpha * r[t - 1] ** 2 + p.beta * h[t - 1]
    esperado = 0.5 * np.sum(np.log(2 * np.pi) + np.log(h) + r**2 / h)
    assert nll(r, p, 1e-4) == pytest.approx(esperado, rel=1e-13)


def test_ewma_recursion_directa():
    rng = np.random.default_rng(1)
    r = rng.normal(0, 0.01, 30)
    h = [2e-4]
    for x in r:
        h.append(0.94 * h[-1] + 0.06 * x**2)
    np.testing.assert_allclose(ewma_varianza(r, h0=2e-4), h, rtol=1e-13)


@pytest.mark.parametrize("lam,h0", [(0.0, 1e-4), (1.0, 1e-4), (0.94, 0.0),
                                    (0.94, np.nan)])
def test_ewma_entradas_invalidas(lam, h0):
    with pytest.raises(ValueError):
        ewma_varianza(np.ones(5) * 0.01, h0=h0, lam=lam)


def test_pronosticos_c02_sin_mirar_el_futuro(sint):
    r = pd.Series(sint["synthetic_log_return"].to_numpy())
    f = pronosticos_c02(r.iloc[:1060], ventana=1000, cada=21)
    assert len(f) == 60
    assert sorted(f["t_estimacion"].unique()) == [1000, 1021, 1042]
    # Cambiar observaciones futuras no altera un pronóstico ya hecho.
    r2 = r.iloc[:1060].copy()
    r2.iloc[1030:] *= 5
    g = pronosticos_c02(r2, ventana=1000, cada=21)
    pd.testing.assert_frame_equal(f.iloc[:30].drop(columns="r2"),
                                  g.iloc[:30].drop(columns="r2"))
