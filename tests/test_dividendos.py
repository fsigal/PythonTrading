import numpy as np
import pandas as pd

from trading_research.seccion_cruzada.dividendos import (
    armar_selector, codigo_base, dividendos_implicitos, factor_splits_posteriores,
    rendimientos, tabla_splits,
)


def _precios(dias=600, valor=50.0, cols=("A",)):
    fechas = pd.bdate_range("2010-01-04", periods=dias)
    return pd.DataFrame(valor, index=fechas, columns=list(cols))


def _div(fechas_valores, moneda="USD"):
    return [{"date": d, "value": v, "unadjustedValue": v, "currency": moneda}
            for d, v in fechas_valores]


def test_codigo_base():
    assert codigo_base("ABC#2~3") == "ABC"
    assert codigo_base("KO") == "KO"


def test_sin_anticipacion_y_ventana_12_meses():
    br = _precios()
    trimestral = [("2010-03-01", 0.5), ("2010-06-01", 0.5), ("2010-09-01", 0.5),
                  ("2010-12-01", 0.5), ("2011-03-01", 0.5)]
    datos = {"A": {"div": _div(trimestral), "splits": []}}
    pos = [br.index.get_loc(pd.Timestamp(d)) for d in ("2010-02-26", "2010-03-01", "2011-02-28", "2011-03-01")]
    y, _ = rendimientos(br, pos, datos)
    v = y["A"].to_numpy()
    assert v[0] == 0.0                      # antes de la primera fecha ex
    assert np.isclose(v[1], 0.5 / 50)       # la fecha ex ya ocurrió
    assert np.isclose(v[2], 2.0 / 50)       # 4 pagos en 365 días
    assert np.isclose(v[3], 2.0 / 50)       # sale 2010-03-01, entra 2011-03-01


def test_splits_expresan_todo_en_acciones_de_hoy():
    br = _precios()
    corte = br.index.get_loc(pd.Timestamp("2010-07-01"))
    br.iloc[corte:] = 25.0  # split 2:1 el 2010-07-01
    # EODHD informa `value` ajustado por splits posteriores (0,5 bruto -> 0,25).
    datos = {"A": {"div": _div([("2010-03-01", 0.25), ("2010-09-01", 0.25)]),
                   "splits": [{"date": "2010-07-01", "split": "2.000000/1.000000"}]}}
    pos = [br.index.get_loc(pd.Timestamp(d)) for d in ("2010-06-30", "2010-12-31")]
    y, _ = rendimientos(br, pos, datos)
    assert np.allclose(y["A"].to_numpy(), [0.5 / 50, 0.5 / 25])


def test_especiales_y_maximo():
    br = _precios(cols=("A", "B"))
    pagos = [("2010-03-01", 0.5), ("2010-06-01", 0.5), ("2010-09-01", 3.0)]  # especial
    datos = {"A": {"div": _div(pagos), "splits": []},
             "B": {"div": _div([(d, 3.0) for d in ("2010-03-01", "2010-06-01", "2010-09-01", "2010-12-01")]),
                   "splits": []}}  # 24% > 20%
    pos = [br.index.get_loc(pd.Timestamp("2010-12-31"))]
    y, st = rendimientos(br, pos, datos)
    assert np.isclose(y.iloc[0]["A"], 1.0 / 50)
    assert np.isnan(y.iloc[0]["B"])
    assert st["especiales"] == 1  # 3,0 (>2× mediana)
    assert st["sobre_maximo"] == 1
    y2, _ = rendimientos(br, pos, datos, excluir_especiales=False)
    assert np.isclose(y2.iloc[0]["A"], 4.0 / 50)


def test_especial_por_precio():
    br = _precios()
    datos = {"A": {"div": _div([("2010-03-01", 6.0)]), "splits": []}}  # 12% del precio
    y, st = rendimientos(br, [300], datos)
    assert st["especiales"] == 1 and y.iloc[0]["A"] == 0.0


def test_moneda_no_usd_descartada():
    br = _precios()
    datos = {"A": {"div": _div([("2010-03-01", 1.0)], moneda="CAD"), "splits": []}}
    y, _ = rendimientos(br, [300], datos)
    assert y.iloc[0]["A"] == 0.0


def test_factor_splits():
    spl = tabla_splits([{"date": "2010-01-05", "split": "2/1"}, {"date": "2010-01-07", "split": "3/1"}])
    f = factor_splits_posteriores(pd.bdate_range("2010-01-04", periods=4), spl)
    assert np.allclose(f, [6, 3, 3, 1])


def test_selector_toma_fraccion_superior():
    br = _precios(cols=list("ABCDEFGHIJ"))
    rend = pd.DataFrame([np.linspace(0, 0.09, 10)], index=[br.index[300]], columns=br.columns)
    sel = armar_selector(br.index, rend, 0.2)
    assert list(sel(300, br.columns)) == ["J", "I"]


def test_dividendo_implicito():
    br = pd.DataFrame({"A": [100.0, 99.0, 99.0]}, index=pd.bdate_range("2010-01-04", periods=3))
    aj = br.copy()
    aj.iloc[0] = 100.0 * (1 - 1.0 / 100)  # dividendo de 1 con fecha ex el día 2
    d = dividendos_implicitos(aj, br)
    assert np.isclose(d.iloc[1, 0], 0.01)
