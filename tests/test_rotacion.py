import numpy as np
import pandas as pd
import pytest

from trading_research.rotacion import (ACTIVOS_ROTACION, ejecutar_pesos, empalmar, pesos_60_40,
                                       pesos_dual_momentum, pesos_momentum_top, pesos_tendencia,
                                       precios_fin_de_mes)

TODOS = ACTIVOS_ROTACION + ["SHY"]


def test_empalme_usa_sustituto_y_luego_etf():
    idx = pd.bdate_range("2020-01-01", periods=5)
    sust = pd.Series([100, 110, 121, 133.1, 146.41], index=idx)  # +10% diario
    etf = pd.Series([np.nan, np.nan, 50, 55, 66], index=idx)      # +10%, +20%
    s = empalmar(etf, sust, gasto_anual=0.0)
    r = s.pct_change().dropna().to_numpy()
    assert np.allclose(r, [0.10, 0.10, 0.10, 0.20])
    s2 = empalmar(etf, sust, gasto_anual=0.252)  # 0,1% diario
    assert np.allclose(s2.pct_change().dropna().to_numpy()[:2], [0.099, 0.099])
    assert np.isclose(s2.pct_change().iloc[-1], 0.20)  # al ETF no se le resta


def test_fin_de_mes_y_60_40():
    idx = pd.bdate_range("2020-01-01", "2020-03-31")
    px = pd.DataFrame({"SPY": np.arange(len(idx)) + 1.0, "IEF": 1.0}, index=idx)
    pm = precios_fin_de_mes(px)
    assert list(pm.index.strftime("%m-%d")) == ["01-31", "02-28", "03-31"]
    w = pesos_60_40(pm)
    assert np.allclose(w["SPY"], 0.6) and np.allclose(w["IEF"], 0.4)


def _mensual(tendencias: dict, meses=14):
    idx = pd.date_range("2019-01-31", periods=meses, freq="ME")
    return pd.DataFrame({a: 100 * (1 + tendencias.get(a, 0.0)) ** np.arange(meses)
                         for a in TODOS}, index=idx)


def test_dual_momentum():
    pm = _mensual({"SPY": 0.01, "EFA": 0.02, "SHY": 0.001})
    w = pesos_dual_momentum(pm)
    assert w.iloc[:12].isna().all().all()
    assert w.iloc[-1]["EFA"] == 1.0 and w.iloc[-1].sum() == 1.0
    pm2 = _mensual({"SPY": -0.01, "EFA": -0.02, "SHY": 0.001})
    assert pesos_dual_momentum(pm2).iloc[-1]["IEF"] == 1.0


def test_tendencia():
    pm = _mensual({"SPY": 0.01, "EFA": -0.01, "GLD": 0.02})
    w = pesos_tendencia(pm).iloc[-1]
    assert np.isclose(w.sum(), 1.0)
    assert np.isclose(w["SPY"], 1 / 7) and np.isclose(w["GLD"], 1 / 7) and w["EFA"] == 0
    # EFA en baja y los 4 planos (precio = media, no la supera) van a SHY
    assert np.isclose(w["SHY"], 5 / 7)


def test_momentum_top_con_filtro_absoluto():
    pm = _mensual({"SPY": 0.03, "GLD": 0.02, "EEM": -0.001, "SHY": 0.0005,
                   "EFA": -0.02, "IEF": -0.01, "VNQ": -0.03, "GSG": -0.04})
    w = pesos_momentum_top(pm).iloc[-1]
    assert np.isclose(w["SPY"], 1 / 3) and np.isclose(w["GLD"], 1 / 3)
    assert np.isclose(w["SHY"], 1 / 3) and w["EEM"] == 0  # EEM elegido pero < SHY


def test_motor_deriva_costos_y_rebalanceo():
    idx = pd.bdate_range("2020-01-31", periods=4)
    px = pd.DataFrame({"A": [100, 110, 110, 121.0], "B": [100, 100, 100, 100.0]}, index=idx)
    obj = pd.DataFrame({"A": [0.5], "B": [0.5]}, index=idx[:1])
    df = ejecutar_pesos(px, obj, costo_bps=10, slippage_bps=5)
    # día 1: 0,5·10% − costo de entrada 1,0·0,15%
    assert np.isclose(df["r_estrategia"].iloc[0], 0.05 - 0.0015)
    assert np.isclose(df["turnover"].iloc[0], 1.0)
    # día 3: peso derivado de A = 55/105
    assert np.isclose(df["r_estrategia"].iloc[2], 55 / 105 * 0.10)
    # rebalanceo en el día 2 vuelve a 50/50 con turnover 2·|55/105 − 0,5|
    obj2 = pd.DataFrame({"A": [0.5, 0.5], "B": [0.5, 0.5]}, index=[idx[0], idx[2]])
    df2 = ejecutar_pesos(px, obj2, costo_bps=10, slippage_bps=5)
    assert np.isclose(df2["turnover"].iloc[2], 2 * (55 / 105 - 0.5))
    assert np.isclose(df2["r_estrategia"].iloc[2], 0.05 - 2 * (55 / 105 - 0.5) * 0.0015)


def test_motor_rechaza_pesos_invalidos():
    idx = pd.bdate_range("2020-01-31", periods=3)
    px = pd.DataFrame({"A": [1.0, 1.1, 1.2]}, index=idx)
    with pytest.raises(ValueError):
        ejecutar_pesos(px, pd.DataFrame({"A": [0.7]}, index=idx[:1]), 0, 0)
