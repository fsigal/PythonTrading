import numpy as np
import pandas as pd
import pytest

from trading_research.datos import MuestraBloqueadaError
from trading_research.seccion_cruzada import (
    Panel, ReglasUniverso, alfa_hac, backtest_mensual, carteras_aleatorias,
    fechas_rebalanceo, momentum, sharpe_deflactado, volatilidad_baja,
)
from trading_research.seccion_cruzada.backtest import (
    calcular_elegibles, selector_por_senal, selector_universo,
)

REGLAS = ReglasUniverso(precio_minimo=5, ventana_liquidez=21, top_liquidez=None, historia_minima=252)


def _panel(n=40, dias=1000, semilla=0, deslistar=None, drift=None):
    rng = np.random.default_rng(semilla)
    fechas = pd.bdate_range("2005-01-03", periods=dias)
    mu = np.zeros(n) if drift is None else drift
    r = rng.normal(mu / 252, 0.02, size=(dias, n))
    p = 50 * np.exp(np.cumsum(r, axis=0))
    cols = [f"T{i:02d}" for i in range(n)]
    precio = pd.DataFrame(p, index=fechas, columns=cols)
    for t, pos in (deslistar or {}).items():
        precio.iloc[pos:, cols.index(t)] = np.nan
    vol = pd.DataFrame(1e5, index=fechas, columns=cols).where(precio.notna())
    return Panel(precio, precio.copy(), vol)


def test_bloquea_fechas_desde_2023():
    pn = _panel(dias=300)
    p = pn.precio_ajustado.copy()
    p.index = pd.bdate_range("2022-06-01", periods=300)
    with pytest.raises(MuestraBloqueadaError):
        Panel(p, p, pn.volumen.set_axis(p.index))


def test_rebalanceo_primera_sesion_del_mes():
    fechas = pd.bdate_range("2010-01-01", "2010-04-30")
    pos = fechas_rebalanceo(fechas)
    assert [fechas[i].day for i in pos] == [1, 1, 1]  # feb, mar, abr (ene es la pos 0)


def test_senal_sin_anticipacion():
    pn = _panel()
    hasta = 600
    base = momentum(pn.precio_ajustado, hasta)
    alterado = pn.precio_ajustado.copy()
    alterado.iloc[hasta + 1 :] *= 3.0
    pd.testing.assert_series_equal(base, momentum(alterado, hasta))
    pd.testing.assert_series_equal(volatilidad_baja(pn.precio_ajustado, hasta),
                                   volatilidad_baja(alterado, hasta))


def test_deslistado_aplica_retorno_y_pasa_a_efectivo():
    pn = _panel(n=5, deslistar={"T00": 700})
    pn.retorno_deslistado_defecto = -1.0  # quiebra total
    reb = fechas_rebalanceo(pn.precio_ajustado.index, desde="2007-09-01")
    univ = calcular_elegibles(pn, reb, REGLAS)
    res = backtest_mensual(pn, selector_universo, reb, univ, costo=0, slippage=0)
    per = res.periodos
    fila = per[(per["n_deslistadas"] == 1)]
    assert len(fila) == 1
    a = pn.precio_ajustado.index.get_loc(fila.index[0])
    b = pn.precio_ajustado.index.get_loc(fila["fin"].iloc[0])
    P = pn.precio_ajustado
    otros = [(P.iloc[b, i] / P.iloc[a, i] - 1) for i in range(1, 5)]
    assert fila["r_bruto"].iloc[0] == pytest.approx((sum(otros) - 1.0) / 5)
    # Desde el mes siguiente no se vuelve a elegir y no está en el universo.
    siguiente = per.index[per.index > fila.index[0]][0]
    assert per.loc[siguiente, "n_acciones"] == 4


def test_sin_deslistadas_habria_sesgo_de_supervivencia():
    """Quitar del panel a la empresa que quiebra mejora el resultado: el motor sí la incluye."""
    pn = _panel(n=5, deslistar={"T00": 700})
    pn.retorno_deslistado_defecto = -1.0
    reb = fechas_rebalanceo(pn.precio_ajustado.index, desde="2007-09-01")
    con = backtest_mensual(pn, selector_universo, reb, calcular_elegibles(pn, reb, REGLAS))
    sobrev = Panel(*(df.drop(columns="T00") for df in (pn.precio_ajustado, pn.precio_bruto, pn.volumen)))
    sin = backtest_mensual(sobrev, selector_universo, reb, calcular_elegibles(sobrev, reb, REGLAS))
    assert con.resumen()["cagr"] < sin.resumen()["cagr"]


def test_costos_por_turnover():
    pn = _panel(n=10)
    reb = fechas_rebalanceo(pn.precio_ajustado.index, desde="2006-01-01")
    univ = calcular_elegibles(pn, reb, REGLAS)
    res = backtest_mensual(pn, selector_universo, reb, univ)
    primero = res.periodos.iloc[0]
    assert primero["turnover"] == pytest.approx(1.0)  # compra inicial desde efectivo
    assert primero["costo"] == pytest.approx(0.0015)
    assert (res.periodos["turnover"].iloc[1:] < 0.5).all()  # solo rebalanceo por deriva


def test_momentum_detecta_senal_sembrada():
    """Con persistencia sembrada en los retornos, la cartera de momentum gana al universo."""
    rng = np.random.default_rng(3)
    n, dias = 60, 2500
    fechas = pd.bdate_range("2001-01-01", periods=dias)
    mu = np.zeros((dias, n))
    nivel = rng.normal(0, 0.25, n)
    for t in range(dias):
        if t % 252 == 0:
            nivel = 0.7 * nivel + rng.normal(0, 0.25, n)  # rentabilidad esperada persistente
        mu[t] = nivel / 252
    p = 50 * np.exp(np.cumsum(mu + rng.normal(0, 0.015, (dias, n)), axis=0))
    precio = pd.DataFrame(p, index=fechas, columns=[f"S{i}" for i in range(n)])
    pn = Panel(precio, precio.copy(), pd.DataFrame(1e5, index=fechas, columns=precio.columns))
    reb = fechas_rebalanceo(fechas, desde="2002-06-01")
    univ = calcular_elegibles(pn, reb, REGLAS)
    mom = backtest_mensual(pn, selector_por_senal(pn, momentum, fraccion=0.2), reb, univ)
    ew = backtest_mensual(pn, selector_universo, reb, univ)
    assert mom.resumen()["sharpe"] > ew.resumen()["sharpe"]
    a = alfa_hac(mom.r_neto, ew.r_neto)
    assert a["t_alfa"] > 2

    tam = dict(zip(reb, mom.periodos["n_acciones"]))
    nula = carteras_aleatorias(pn, reb, univ, tam, n=30)
    assert mom.resumen()["sharpe"] > np.quantile(nula, 0.95)


def test_sharpe_deflactado_penaliza_muchas_pruebas():
    rng = np.random.default_rng(1)
    r = rng.normal(0.01, 0.04, 120)
    una = sharpe_deflactado(r, 1, 0.0)
    muchas = sharpe_deflactado(r, 100, 0.01)
    assert muchas["psr"] < una["psr"]
    assert muchas["umbral_mensual"] > 0


def test_filtro_simbolos_y_paneles_sin_fechas_bloqueadas():
    from trading_research.datos.universo_eodhd import armar_paneles, filtrar_simbolos
    sims = [
        {"Code": "AAA", "Exchange": "NYSE", "Type": "Common Stock"},
        {"Code": "BBB", "Exchange": "NASDAQ", "Type": "Common Stock"},
        {"Code": "CCC", "Exchange": "NYSE", "Type": "ETF"},
    ]
    assert filtrar_simbolos(sims, True)["Code"].tolist() == ["AAA", "BBB"]  # todas las bolsas, solo ordinarias
    df = pd.DataFrame({"date": pd.to_datetime(["2022-12-30", "2023-01-03"]), "close": [10, 11],
                       "adjusted_close": [9, 10], "volume": [100, 100]})
    aj, br, vo = armar_paneles({"AAA": df})
    assert aj.index.max() == pd.Timestamp("2022-12-30")


def test_limpieza_picos_y_huecos():
    from trading_research.datos.limpieza import partir_por_huecos, quitar_picos
    f = pd.bdate_range("2005-01-03", periods=300)
    p = pd.DataFrame({"A": np.linspace(10, 12, 300), "B": np.linspace(20, 22, 300)}, index=f)
    p.iloc[100, 0] = 1000.0  # pico ×100 que se revierte
    limpio, k = quitar_picos(p)
    assert k == 1 and np.isnan(limpio.iloc[100, 0]) and limpio["B"].notna().all()
    q = p.copy(); q.iloc[120:200, 1] = np.nan  # hueco de 80 sesiones
    (partido,) = partir_por_huecos(q)
    assert set(partido.columns) == {"A", "B", "B#2"}
    assert partido["B"].last_valid_index() == f[119] and partido["B#2"].first_valid_index() == f[200]


def test_corte_de_nivel_distingue_error_de_ajuste_de_quiebra():
    from trading_research.datos.limpieza import cortes_de_nivel, partir_en
    f = pd.bdate_range("2005-01-03", periods=10)
    aj = pd.DataFrame({"ERR": [300.0] * 5 + [0.2] * 5, "QUIEBRA": [30.0] * 5 + [2.0] * 5}, index=f)
    br = pd.DataFrame({"ERR": [12.0] * 10, "QUIEBRA": [30.0] * 5 + [2.0] * 5}, index=f)
    c = cortes_de_nivel(aj, br)
    assert c["ERR"].sum() == 1 and c["QUIEBRA"].sum() == 0
    a2, _, _, sin_desl = partir_en(aj, br, br.copy(), c)
    assert set(a2.columns) == {"ERR", "ERR~2", "QUIEBRA"} and sin_desl == ["ERR"]
