import numpy as np
import pandas as pd

from trading_research.riesgo import (bootstrap_diferencia_sharpe, ejecutar_vol_target,
                                     exposicion_vol_target, sharpe_deflactado_diario)


def test_exposicion_tope_y_banda():
    idx = pd.bdate_range("2020-01-01", periods=4)
    sig = np.array([0.30, 0.10, 0.155, 0.16])  # vol anual pronosticada
    h = pd.Series(sig**2 / 252, index=idx)
    w = exposicion_vol_target(h, objetivo=0.15, tope=1.0, banda=0.10)
    assert np.allclose(w.iloc[:2], [0.5, 1.0])
    # 0,15/0,155 ≈ 0,968 y 0,15/0,16 ≈ 0,94: dentro de la banda, no cambia
    assert np.allclose(w.iloc[2:], 1.0)
    w2 = exposicion_vol_target(h, objetivo=0.15, tope=1.5, banda=0.0)
    assert np.isclose(w2.iloc[1], 1.5)


def test_financiacion_solo_si_apalancado():
    idx = pd.bdate_range("2020-01-01", periods=3)
    p = pd.Series([100.0, 101.0, 102.0], index=idx)
    df = ejecutar_vol_target(p, pd.Series([1.5, 1.5, 1.5], index=idx), 0, 0, 0.035)
    assert np.all(df["financiacion"] > 0)
    df1 = ejecutar_vol_target(p, pd.Series([1.0, 1.0, 1.0], index=idx), 0, 0, 0.035)
    assert np.all(df1["financiacion"] == 0)


def test_bootstrap_identicas_y_dsr():
    rng = np.random.default_rng(0)
    r = rng.normal(0.0005, 0.01, 1500)
    b = bootstrap_diferencia_sharpe(r, r, n=200)
    assert b["diferencia"] == 0 and b["ic90"] == [0.0, 0.0]
    d1 = sharpe_deflactado_diario(r, 1, 0.0)
    d4 = sharpe_deflactado_diario(r, 4, 1e-4)
    assert d4["dsr"] < d1["dsr"]
