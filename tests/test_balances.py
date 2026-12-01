import zipfile

import numpy as np
import pandas as pd
import pytest

from trading_research.datos import sharadar
from trading_research.seccion_cruzada.balances import (
    armar_selector, capitalizacion, puntaje, senales_corte, ultimo_balance,
)


def _fila(ticker, dim, datekey, **v):
    base = {"ticker": ticker, "dimension": dim, "datekey": pd.Timestamp(datekey),
            "reportperiod": pd.Timestamp(datekey) - pd.Timedelta(days=40)}
    return {**base, **v}


def test_ultimo_balance_estrictamente_anterior_y_no_viejo():
    b = pd.DataFrame([
        _fila("A", "ARQ", "2010-01-15", assets=1.0),
        _fila("A", "ARQ", "2010-04-30", assets=2.0),   # presentado el mismo día del corte
        _fila("B", "ARQ", "2008-12-31", assets=9.0),   # más de 15 meses
        _fila("A", "ART", "2010-03-01", assets=7.0),   # otra dimensión
    ])
    u = ultimo_balance(b, "ARQ", pd.Timestamp("2010-04-30"))
    assert list(u.index) == ["A"]
    assert u.loc["A", "assets"] == 1.0
    u2 = ultimo_balance(b, "ARQ", pd.Timestamp("2010-05-03"))
    assert u2.loc["A", "assets"] == 2.0


def _paneles():
    fechas = pd.bdate_range("2010-01-01", "2010-12-31")
    bruto = pd.DataFrame({"A": 100.0, "B": 20.0}, index=fechas)
    factor = pd.DataFrame({"A": 1.0, "B": 1.0}, index=fechas)
    # Split 2:1 de A el 1/7: el precio sin ajustar cae a la mitad, F pasa de 2 a 1
    # (el precio ajustado por splits queda en 50 todo el año).
    bruto.loc["2010-07-01":, "A"] = 50.0
    factor.loc[:"2010-06-30", "A"] = 2.0
    return bruto, factor


def test_capitalizacion_usa_acciones_en_base_actual():
    bruto, factor = _paneles()
    # Sharadar reexpresa las acciones por splits posteriores: las 10 acciones
    # presentadas en marzo (antes del split 2:1) figuran como 20.
    q = pd.DataFrame({"datekey": [pd.Timestamp("2010-03-01")], "sharesbas": [20.0]}, index=["A"])
    # Antes del split: 20 × (100 / 2) = 1000 = 10 acciones reales × 100.
    antes = bruto.index.get_loc(pd.Timestamp("2010-05-31"))
    assert capitalizacion(q, bruto, factor, antes)["A"] == pytest.approx(1000.0)
    # Después del split: 20 × 50 = 1000.
    despues = bruto.index.get_loc(pd.Timestamp("2010-09-30"))
    assert capitalizacion(q, bruto, factor, despues)["A"] == pytest.approx(1000.0)


def test_senales_y_casos_invalidos():
    bruto, factor = _paneles()
    b = pd.DataFrame([
        _fila("A", "ARQ", "2010-08-02", sharesbas=20.0, debt=200.0, cashneq=100.0, assets=500.0),
        _fila("A", "ART", "2010-08-02", ebit=110.0, gp=250.0),
        _fila("B", "ARQ", "2010-08-02", sharesbas=10.0, debt=np.nan, cashneq=500.0, assets=0.0),
        _fila("B", "ART", "2010-08-02", ebit=5.0, gp=1.0),
    ])
    hasta = bruto.index.get_loc(pd.Timestamp("2010-09-30"))
    s = senales_corte(b, bruto, factor, hasta)
    # A: EV = 20 × 50 + 200 − 100 = 1100 → EBIT/EV = 0,1; GP/A = 0,5.
    assert s.loc["A", "B1"] == pytest.approx(0.1)
    assert s.loc["A", "B2"] == pytest.approx(0.5)
    # B: EV = 200 + 0 − 500 < 0 y activos 0 → ambas fuera.
    assert np.isnan(s.loc["B", "B1"]) and np.isnan(s.loc["B", "B2"])


def test_b3_promedia_rangos_y_selector_excluye_financieras():
    sen = pd.DataFrame({"B1": [0.1, 0.2, 0.3, 0.4, np.nan],
                        "B2": [0.4, 0.3, 0.2, 0.9, 0.5]}, index=list("ABCDE"))
    p = puntaje(sen, "B3", pd.Index(list("ABCDE")))
    assert "E" not in p.index and p.idxmax() == "D"
    reg = []
    sel = armar_selector({5: sen}, "B2", excluidas={"D"}, fraccion=0.25, registro=reg)
    elegidos = sel(5, pd.Index(list("ABCDE")))
    assert list(elegidos) == ["E"]            # D (financiera) queda fuera
    assert reg[0] == {"hasta": 5, "elegibles": 4, "con_senal": 4}


def _zip(ruta, df):
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr(ruta.name.replace(".zip", ""), df.to_csv(index=False))


def test_carga_corta_en_2022(tmp_path):
    precios = pd.DataFrame({"ticker": ["A"] * 3, "date": ["2022-12-30", "2023-01-03", "1999-12-31"],
                            "close": 1.0, "volume": 1.0, "closeadj": 1.0, "closeunadj": 1.0})
    _zip(tmp_path / "stocks.csv.zip", precios)
    p = sharadar.cargar_precios(tmp_path, ["A"])
    assert p["date"].max() == pd.Timestamp("2022-12-30") and len(p) == 1
    bal = pd.DataFrame({"ticker": "A", "dimension": ["ARQ", "ARQ", "MRQ"],
                        "datekey": ["2022-11-01", "2023-02-01", "2022-11-01"], "ebit": 1.0})
    _zip(tmp_path / "fundamentals.csv.zip", bal)
    b = sharadar.cargar_balances(tmp_path)
    assert list(b["dimension"]) == ["ARQ"] and b["datekey"].max() < pd.Timestamp("2023-01-01")
    with pytest.raises(PermissionError):
        sharadar.verificar_corte(pd.DataFrame({"date": ["2023-01-02"]}), "date")


def test_balances_con_columna_date_como_fecha_de_presentacion(tmp_path):
    bal = pd.DataFrame({"ticker": "A", "dimension": "ART", "date": ["2015-03-01"], "gp": 2.0})
    _zip(tmp_path / "fundamentals.csv.zip", bal)
    b = sharadar.cargar_balances(tmp_path)
    assert b["datekey"].iloc[0] == pd.Timestamp("2015-03-01")


def test_paneles_volumen_en_dolares_y_factor_split():
    largo = pd.DataFrame({"ticker": "A", "date": pd.to_datetime(["2010-01-04", "2010-01-05"]),
                          "close": [50.0, 50.0], "volume": [200.0, 200.0],
                          "closeadj": [49.0, 50.0], "closeunadj": [100.0, 50.0]})
    p = sharadar.paneles_precios(largo)
    dolares = p["bruto"] * p["volumen"]
    assert np.allclose(dolares["A"], 50.0 * 200.0)
    assert list(p["factor_split"]["A"]) == [2.0, 1.0]


def test_deslistado_por_fusion_y_ordinarias():
    ult = pd.Series(pd.to_datetime(["2010-05-01", "2012-01-01"]), index=["A", "B"])
    acc = pd.DataFrame({"ticker": ["A", "B"], "action": ["acquisitionby", "delisted"],
                        "date": pd.to_datetime(["2010-05-10", "2012-01-02"])})
    r = sharadar.retorno_deslistado(acc, ult)
    assert list(r.index) == ["A"] and r["A"] == 0.0
    t = pd.DataFrame({"category": ["Domestic Common Stock", "ADR Common Stock", "Domestic Common Stock"],
                      "exchange": ["NYSE", "NYSE", "OTC"],
                      "sector": ["Technology", "Technology", "Financial Services"],
                      "sicsector": ["", "", ""]}, index=["X", "Y", "Z"])
    assert list(sharadar.filtrar_ordinarias(t).index) == ["X"]
    assert sharadar.excluir_financieras(t) == {"Z"}


def test_url_y_clave_en_encabezado(monkeypatch):
    monkeypatch.setenv("SHARADAR_API_KEY", "secreta")
    req = sharadar._pedido(sharadar.url_tabla("stocks", years="full"))
    assert "secreta" not in req.full_url
    assert req.get_header("X-api-key") == "secreta"
    with pytest.raises(ValueError):
        sharadar.url_tabla("sf3")
