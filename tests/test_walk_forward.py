import os

import numpy as np
import pandas as pd
import pytest

from trading_research.backtest import ejecutar, resumen, sharpe, volatilidad_anual
from trading_research.senales import senal_buy_and_hold
from trading_research.validacion import seleccion_mac_anual


def _precios_sinteticos(n=2600, semilla=11):
    rng = np.random.default_rng(semilla)
    idx = pd.bdate_range("2005-01-03", periods=n)
    return pd.Series(100 * np.cumprod(1 + rng.normal(3e-4, 0.01, n)), index=idx)


GRILLA = ((20, 100), (40, 150), (50, 200))


def test_selecciona_un_parametro_por_anio_y_solo_mira_el_pasado():
    p = _precios_sinteticos()
    res, sel = seleccion_mac_anual(p, [2010, 2011, 2012], grilla=GRILLA)
    assert [s.anio for s in sel] == [2010, 2011, 2012]
    assert all(s.fin_entrenamiento.year == s.anio - 1 for s in sel)
    assert res.index.min().year == 2010 and res.index.max().year == 2012
    # Cambiar precios de 2012 no altera las selecciones de 2010 y 2011.
    p2 = p.copy()
    p2.loc["2012"] *= np.linspace(1, 0.3, (p2.index.year == 2012).sum())
    _, sel2 = seleccion_mac_anual(p2, [2010, 2011, 2012], grilla=GRILLA)
    assert sel2[:2] == sel[:2]


def test_grilla_invalida():
    with pytest.raises(ValueError):
        seleccion_mac_anual(_precios_sinteticos(), [2010], grilla=((100, 50),))


# --- Paridad con V2.2 (R) sobre el snapshot real: definir TR_EODHD_CSV ---
RUTA_REAL = os.environ.get("TR_EODHD_CSV")
# Valores del proyecto en R (documento sección 4.1 y tabla de V2.2).
V22 = {"cagr": 0.0361, "sharpe": 0.113, "mdd": -0.291, "vol": 0.1430,
       "bh_cagr": 0.1010, "bh_sharpe": 0.450, "bh_mdd": -0.337,
       "selecciones": {2015: (40, 150), 2016: (None, 100), 2017: (40, 100)},
       "sharpe_train": {2015: 1.180, 2016: 0.818, 2017: 0.641},
       "sharpe_oos": {2015: -1.060, 2016: -0.372, 2017: 2.520}}


@pytest.fixture(scope="module")
def real():
    from trading_research.datos import cargar_eodhd
    return cargar_eodhd(RUTA_REAL)["adjusted_close"]


@pytest.mark.skipif(not RUTA_REAL, reason="TR_EODHD_CSV no definido")
def test_paridad_buy_and_hold_v22(real):
    q = real["2014-12-31":]
    m = resumen(ejecutar(q, senal_buy_and_hold(q)))
    assert m["cagr"] == pytest.approx(V22["bh_cagr"], abs=5e-4)
    assert m["sharpe"] == pytest.approx(V22["bh_sharpe"], abs=2e-3)
    assert m["drawdown_maximo"] == pytest.approx(V22["bh_mdd"], abs=1e-3)


@pytest.mark.skipif(not RUTA_REAL, reason="TR_EODHD_CSV no definido")
def test_paridad_walk_forward_v22(real):
    res, sel = seleccion_mac_anual(real, list(range(2015, 2023)))
    por_anio = {s.anio: s for s in sel}
    for y, (k, l) in V22["selecciones"].items():
        assert por_anio[y].lenta == l
        if k is not None:
            assert por_anio[y].rapida == k
        assert por_anio[y].sharpe_entrenamiento == pytest.approx(V22["sharpe_train"][y], abs=5e-3)
    for y, s in V22["sharpe_oos"].items():
        assert sharpe(res.loc[str(y), "r_estrategia"]) == pytest.approx(s, abs=1.5e-2)
    m = resumen(res)
    assert m["cagr"] == pytest.approx(V22["cagr"], abs=5e-4)
    assert m["sharpe"] == pytest.approx(V22["sharpe"], abs=2e-3)
    assert m["drawdown_maximo"] == pytest.approx(V22["mdd"], abs=1e-3)
    assert volatilidad_anual(res["r_estrategia"]) == pytest.approx(V22["vol"], abs=5e-4)
