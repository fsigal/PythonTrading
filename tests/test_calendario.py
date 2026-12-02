import numpy as np
import pandas as pd
import pytest

from trading_research.calendario import (activo_spy_extendido, ejecutar_ventana,
                                         efecto_hac, posicion_en_mes, reglas_aleatorias,
                                         ventana_c1, ventana_c2, ventana_c3, vispera_feriado)


def _cal(inicio="2005-01-03", fin="2005-12-30", sin=()):
    cal = pd.bdate_range(inicio, fin)
    return cal.difference(pd.to_datetime(list(sin)))


FERIADOS_2005 = ["2005-01-17", "2005-02-21", "2005-03-25", "2005-05-30", "2005-07-04",
                 "2005-09-05", "2005-11-24", "2005-12-26"]


def test_posicion_en_mes():
    cal = _cal()
    p = posicion_en_mes(cal)
    assert p.loc["2005-01-03", "inicio"] == 1
    assert p.loc["2005-01-31", "fin"] == -1
    assert p.loc["2005-01-28", "fin"] == -2


def test_c1_cuatro_sesiones_por_cambio_de_mes():
    cal = _cal(sin=FERIADOS_2005)
    w = ventana_c1(cal)
    assert w.loc["2005-01-31"] == 1 and w.loc["2005-02-01":"2005-02-03"].eq(1).all()
    assert w.loc["2005-02-04"] == 0 and w.loc["2005-01-28"] == 0
    # 12 meses × 3 primeras + 12 últimas = 48 sesiones
    assert w.sum() == 48


def test_c2_noviembre_a_abril():
    cal = _cal()
    w = ventana_c2(cal)
    assert w.loc["2005-04-29"] == 1 and w.loc["2005-05-02"] == 0
    assert w.loc["2005-10-31"] == 0 and w.loc["2005-11-01"] == 1


def test_vispera_feriado_regular_e_imprevisto():
    cal = _cal("2001-08-27", "2001-12-31",
               sin=["2001-09-03", "2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14",
                    "2001-11-22", "2001-12-25"])
    v = vispera_feriado(cal)
    assert v.loc["2001-08-31"] == 1           # antes del Día del Trabajo
    assert v.loc["2001-09-10"] == 0           # el 11/9 no se podía anticipar
    assert v.loc["2001-11-21"] == 1 and v.loc["2001-12-24"] == 1
    assert v.iloc[-1] == 0                    # última sesión: no se sabe qué sigue
    assert v.sum() == 3


def test_c3_contiene_c1():
    cal = _cal(sin=FERIADOS_2005)
    assert (ventana_c3(cal) >= ventana_c1(cal)).all()
    assert ventana_c3(cal).loc["2005-05-27"] == 1


def test_ejecucion_costos_y_rf():
    cal = _cal("2005-01-03", "2005-01-07")
    r = pd.Series([0.01, 0.02, -0.01, 0.0, 0.03], index=cal)
    w = pd.Series([1, 1, 0, 0, 1], index=cal, dtype=float)
    df = ejecutar_ventana(r, w, 10, 5, rf_anual=0.0)
    esperado = [0.01 - 0.0015, 0.02, -0.0015, 0.0, 0.03 - 0.0015]
    assert np.allclose(df["r_estrategia"], esperado)
    assert df["giro"].sum() == 3


def test_efecto_detecta_ventana_sintetica():
    cal = pd.bdate_range("1990-01-01", "2004-12-31")
    w = ventana_c1(cal)
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.0002, 0.01, len(cal)) + 0.003 * w.to_numpy(), index=cal)
    e = efecto_hac(r, w)
    assert e["t_b"] > 3 and abs(e["b_diario"] - 0.003) < 0.001


def test_reglas_aleatorias_mismo_largo():
    cal = _cal()
    rng = np.random.default_rng(1)
    w = reglas_aleatorias(cal, 4, None, rng)
    por_mes = w.groupby(cal.month).sum()
    assert (por_mes == 4).all()


def test_activo_extendido_y_bloqueo():
    tr = pd.Series([100, 101, 102], index=pd.to_datetime(["1993-01-27", "1993-01-28",
                                                            "1993-01-29"]), dtype=float)
    spy = pd.Series([44, 44.44], index=pd.to_datetime(["1993-01-29", "1993-02-01"]))
    r = activo_spy_extendido(tr, spy)
    assert list(r.index.strftime("%Y-%m-%d")) == ["1993-01-28", "1993-01-29", "1993-02-01"]
    assert r.iloc[-1] == pytest.approx(0.01)
    with pytest.raises(ValueError):
        activo_spy_extendido(tr, pd.Series([1.0, 2.0], index=pd.to_datetime(
            ["2022-12-30", "2023-01-03"])))
    with pytest.raises(ValueError):
        ventana_c1(pd.bdate_range("2022-12-01", "2023-01-05"))
