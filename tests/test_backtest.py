import numpy as np
import pandas as pd
import pytest

from trading_research.backtest import (
    cagr,
    calmar,
    drawdown_maximo,
    ejecutar,
    resumen,
    retorno_acumulado,
    sharpe,
    sortino,
    volatilidad_anual,
)
from trading_research.senales import senal_buy_and_hold, senal_mac


def _precios(valores):
    idx = pd.bdate_range("2015-01-01", periods=len(valores))
    return pd.Series(valores, index=idx, dtype=float)


def test_buy_and_hold_sin_costos_replica_el_activo():
    p = _precios([100, 110, 99, 120])
    res = ejecutar(p, senal_buy_and_hold(p))
    assert res["valor"].iloc[-1] == pytest.approx(1.2)
    assert res["turnover"].tolist() == [1.0, 0.0, 0.0]


def test_la_senal_se_aplica_al_dia_siguiente():
    p = _precios([100, 110, 121, 100])
    expo = pd.Series([0.0, 1.0, 0.0, 0.0], index=p.index)
    res = ejecutar(p, expo)
    # Señal en t=1 gana solo el retorno de t=2 (+10%).
    assert res["r_estrategia"].tolist() == pytest.approx([0.0, 0.10, 0.0])


def test_costos_y_slippage():
    p = _precios([100, 100, 100, 100])
    expo = pd.Series([1.0, 0.0, 1.0, 1.0], index=p.index)
    res = ejecutar(p, expo, costo_bps=10, slippage_bps=5)
    assert res["turnover"].tolist() == [1.0, 1.0, 1.0]
    assert res["costo"].tolist() == pytest.approx([0.0015] * 3)
    assert res["valor"].iloc[-1] == pytest.approx((1 - 0.0015) ** 3)


def test_cambiar_el_futuro_no_altera_el_pasado():
    rng = np.random.default_rng(0)
    p = _precios(100 * np.cumprod(1 + rng.normal(0, 0.01, 400)))
    a = ejecutar(p, senal_mac(p, 20, 50), costo_bps=5)
    p2 = p.copy()
    p2.iloc[300:] *= 0.5
    b = ejecutar(p2, senal_mac(p2, 20, 50), costo_bps=5)
    pd.testing.assert_frame_equal(a.iloc[:298], b.iloc[:298])


def test_senal_mac():
    p = _precios(list(range(1, 11)) + list(range(10, 0, -1)))
    s = senal_mac(p, 2, 4)
    assert s.iloc[:3].tolist() == [0, 0, 0]           # sin media larga completa
    assert s.iloc[3:10].tolist() == [1] * 7            # tendencia alcista
    assert s.iloc[-1] == 0                             # tendencia bajista
    with pytest.raises(ValueError):
        senal_mac(p, 5, 5)


@pytest.mark.parametrize("bad", [[100, np.nan, 101], [100, -1, 101]])
def test_precios_invalidos(bad):
    p = _precios(bad)
    with pytest.raises(ValueError):
        ejecutar(p, senal_buy_and_hold(p))


def test_metricas_valores_conocidos():
    r = pd.Series([0.10, -0.05, 0.02, -0.10, 0.08])
    assert retorno_acumulado(r) == pytest.approx(1.1 * 0.95 * 1.02 * 0.9 * 1.08 - 1)
    assert cagr(r) == pytest.approx((1 + retorno_acumulado(r)) ** (252 / 5) - 1)
    assert volatilidad_anual(r) == pytest.approx(np.std(r, ddof=1) * np.sqrt(252))
    assert sharpe(r, 0.0) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))
    dd = np.sqrt(np.mean(np.minimum(r, 0) ** 2))
    assert sortino(r, 0.0) == pytest.approx(r.mean() / dd * np.sqrt(252))
    # Pico 1.1*0.95*1.02 → valle tras −10%: drawdown = (0.95*0.9 desde 1.1) …
    pico = 1.1
    valle = 1.1 * 0.95 * 1.02 * 0.9
    assert drawdown_maximo(r) == pytest.approx(valle / pico - 1)
    assert calmar(r) == pytest.approx(cagr(r) / abs(valle / pico - 1))


def test_drawdown_desde_el_capital_inicial():
    assert drawdown_maximo(pd.Series([-0.2, 0.1])) == pytest.approx(-0.2)


def test_resumen_claves():
    p = _precios([100, 101, 102, 101, 103])
    m = resumen(ejecutar(p, senal_buy_and_hold(p), costo_bps=10))
    assert m["sesiones"] == 4
    assert m["costos_totales"] == pytest.approx(0.001)
    assert m["turnover_anual"] == pytest.approx(252 / 4)


def test_sharpe_con_tasa_libre_de_riesgo():
    r = pd.Series([0.01, -0.005, 0.002, 0.004])
    ex = r - (1.02 ** (1 / 252) - 1)
    assert sharpe(r, rf_anual=0.02) == pytest.approx(ex.mean() / ex.std(ddof=1) * np.sqrt(252))
