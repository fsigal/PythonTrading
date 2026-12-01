import numpy as np
import pandas as pd
import pytest

from trading_research.rotacion import ejecutar_pesos, precios_fin_de_mes
from trading_research.seccion_cruzada.industrias import (industrias_estadisticas,
                                                         selector_momentum_industria)
from trading_research.sectores import (SECTORES, diferir_una_sesion, pesos_aleatorios,
                                       pesos_igual_peso, pesos_momentum_sectorial)

NOMBRES = list(SECTORES)


def _mensual(tasas, meses=15):
    idx = pd.date_range("2019-01-31", periods=meses, freq="ME")
    return pd.DataFrame({a: 100 * (1 + tasas.get(a, 0.0)) ** np.arange(meses) for a in NOMBRES},
                        index=idx)


def test_momentum_sectorial_elige_los_tres_mejores_y_respeta_el_salto():
    pm = _mensual({"XLK": 0.03, "XLE": 0.02, "XLV": 0.01, "XLU": 0.005})
    w = pesos_momentum_sectorial(pm, meses=12, salto=1)
    assert w.iloc[:12].isna().all().all()
    fila = w.iloc[12]
    assert set(fila[fila > 0].index) == {"XLK", "XLE", "XLV"}
    assert np.isclose(fila.sum(), 1.0)
    # Un salto solo en el último mes no cambia S1 (12-1) pero sí S2 (6-0).
    pm2 = pm.copy()
    pm2.iloc[-1, NOMBRES.index("XLB")] *= 3
    assert w.iloc[-1].equals(pesos_momentum_sectorial(pm2, 12, 1).iloc[-1])
    assert pesos_momentum_sectorial(pm2, 6, 0).iloc[-1]["XLB"] > 0


def test_diferir_ejecuta_en_la_sesion_siguiente():
    cal = pd.bdate_range("2020-01-01", "2020-03-31")
    px = pd.DataFrame({a: 100.0 for a in NOMBRES}, index=cal)
    pm = precios_fin_de_mes(px)
    w = diferir_una_sesion(pesos_igual_peso(pm), cal)
    assert list(w.index.strftime("%m-%d")) == ["02-03", "03-02"]  # la última no tiene t+1


def test_aleatorias_y_ejecucion():
    cal = pd.bdate_range("2020-01-01", "2020-06-30")
    rng = np.random.default_rng(0)
    px = pd.DataFrame(100 * np.cumprod(1 + rng.normal(0, 0.01, (len(cal), 9)), axis=0),
                      index=cal, columns=NOMBRES)
    pm = precios_fin_de_mes(px)
    w = pesos_aleatorios(pm, np.random.default_rng(1))
    assert ((w > 0).sum(axis=1) == 3).all() and np.allclose(w.sum(axis=1), 1)
    df = ejecutar_pesos(px, diferir_una_sesion(w, cal), 10, 5)
    assert df.index[0] > pd.Timestamp("2020-02-03")


def _panel_industrias(n=200, k=5, T=400, semilla=0, deriva=None):
    rng = np.random.default_rng(semilla)
    f = rng.normal(0, 0.01, (T, k)) + (0 if deriva is None else np.asarray(deriva))
    g = np.repeat(np.arange(k), n // k)
    r = 0.005 * rng.normal(size=(T, 1)) + f[:, g] + rng.normal(0, 0.005, (T, n))
    p = pd.DataFrame(100 * np.cumprod(1 + r, axis=0), index=pd.bdate_range("2000-01-03", periods=T),
                     columns=[f"T{i:03d}" for i in range(n)])
    return p, g


def test_industrias_recuperan_grupos():
    p, g = _panel_industrias()
    e = industrias_estadisticas(p, len(p) - 1, p.columns, k=5)
    tabla = pd.crosstab(e.to_numpy(), g)
    assert (tabla > 0).sum(axis=1).eq(1).all() and (tabla > 0).sum(axis=0).eq(1).all()


def test_industrias_no_miran_el_futuro():
    p, _ = _panel_industrias()
    h = 300
    e1 = industrias_estadisticas(p, h, p.columns, k=5)
    p2 = p.copy()
    p2.iloc[h + 1:] = p2.iloc[h + 1:] * np.random.default_rng(5).uniform(0.5, 2, p2.iloc[h + 1:].shape)
    assert e1.equals(industrias_estadisticas(p2, h, p.columns, k=5))


def test_selector_elige_la_industria_que_mas_sube():
    deriva = [0.0, 0.0, 0.004, 0.0, 0.0]
    p, g = _panel_industrias(deriva=deriva)
    sel = selector_momentum_industria(p, meses=6, top=1, k=5)
    elegidas = sel(len(p) - 1, p.columns)
    assert set(g[p.columns.get_indexer(elegidas)]) == {2}
    assert len(elegidas) == 40


def test_industrias_con_pocos_datos_devuelven_vacio():
    p, _ = _panel_industrias()
    assert industrias_estadisticas(p, 100, p.columns, k=5).empty
