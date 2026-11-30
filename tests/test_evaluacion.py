import numpy as np
import pytest
import statsmodels.api as sm

from trading_research.evaluacion import prueba_unilateral_hac, qlike, rezago_newey_west
from trading_research.gobernanza import OperacionNoAutorizadaError, exigir_autorizacion


def test_qlike_minimo_en_la_varianza_verdadera():
    r2 = np.array([4e-4])
    hs = np.linspace(1e-4, 1e-3, 901)
    vals = [qlike(np.array([h]), r2)[0] for h in hs]
    assert hs[int(np.argmin(vals))] == pytest.approx(4e-4)


def test_qlike_rechaza_h_no_positivo():
    with pytest.raises(ValueError):
        qlike(np.array([0.0]), np.array([1e-4]))


def test_hac_coincide_con_statsmodels():
    rng = np.random.default_rng(7)
    e = rng.normal(size=800)
    d = 0.05 + np.convolve(e, [1, 0.6, 0.3], mode="same")
    L = rezago_newey_west(d.size)
    res = prueba_unilateral_hac(d, rezagos=L)
    ols = sm.OLS(d, np.ones_like(d)).fit(cov_type="HAC",
                                         cov_kwds={"maxlags": L, "use_correction": False})
    assert res.estadistico == pytest.approx(ols.tvalues[0], rel=1e-10)


def test_prueba_unilateral_direccion():
    rng = np.random.default_rng(3)
    assert prueba_unilateral_hac(0.5 + rng.normal(size=500)).rechaza_h0
    assert not prueba_unilateral_hac(-0.5 + rng.normal(size=500)).rechaza_h0


@pytest.mark.parametrize("clave", ["confirmatory_authorization", "operational_authorized",
                                   "signal_eligible", "broker_execution",
                                   "confirmatory_budget"])
def test_gobernanza_bloquea_por_defecto(clave):
    with pytest.raises(OperacionNoAutorizadaError):
        exigir_autorizacion(clave)
