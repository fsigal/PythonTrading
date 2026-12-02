"""Cartera 60/40 + V1 (opción 2) con datos sintéticos."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from trading_research.datos.prospectivo import INICIO_MUESTRA_PROSPECTIVA
from trading_research.paper_trading import (ID_REGLA_6040, RegistroCorruptoError, agregar,
                                            decidir, decidir_6040, indice_6040, leer_registro,
                                            simular_6040)
from trading_research.paper_trading.cartera_6040 import es_primera_sesion_del_mes

UTC = timezone.utc


def _px(n_prosp: int = 40, semilla: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    idx = pd.bdate_range(end=pd.Timestamp(INICIO_MUESTRA_PROSPECTIVA) - pd.Timedelta(days=1),
                         periods=101).append(
        pd.bdate_range(start=INICIO_MUESTRA_PROSPECTIVA, periods=n_prosp))
    spy = 500 * np.exp(np.cumsum(rng.normal(0.0003, 0.015, len(idx))))
    ief = 95 * np.exp(np.cumsum(rng.normal(0.0001, 0.005, len(idx))))
    return pd.DataFrame({"SPY": spy, "IEF": ief}, index=idx)


def _cierre(t: pd.Timestamp) -> datetime:
    return datetime(t.year, t.month, t.day, 23, 0, tzinfo=UTC)


def test_indice_pesos_fijos_diarios():
    px = _px()
    ind = indice_6040(px)
    r = px.pct_change().iloc[1:]
    esperado = 0.6 * r["SPY"] + 0.4 * r["IEF"]
    assert ind.iloc[0] == 1.0
    assert np.allclose(ind.pct_change().iloc[1:], esperado)


def test_falta_un_activo_o_una_fecha():
    px = _px()
    with pytest.raises(ValueError):
        indice_6040(px[["SPY"]])
    px.iloc[50, 1] = np.nan
    with pytest.raises(ValueError):
        indice_6040(px)


def test_decision_es_v1_sobre_el_indice_y_pesos_suman_uno():
    px = _px()
    d, extra = decidir_6040(px, None)
    ref = decidir(indice_6040(px), None)
    assert d == ref
    assert extra["peso_spy"] == pytest.approx(0.6 * d.exposicion)
    assert extra["peso_ief"] == pytest.approx(0.4 * d.exposicion)
    assert extra["peso_spy"] + extra["peso_ief"] + extra["peso_efectivo"] == pytest.approx(1)
    assert extra["rebalancear"]  # primera decisión: comprar


def test_rebalanceo_primer_dia_del_mes():
    idx = pd.DatetimeIndex(["2026-11-27", "2026-11-30", "2026-12-01", "2026-12-02"])
    assert not es_primera_sesion_del_mes(idx, idx[1])
    assert es_primera_sesion_del_mes(idx, idx[2])
    assert not es_primera_sesion_del_mes(idx, idx[3])


def test_registro_6040_y_no_mezcla_reglas(tmp_path):
    px = _px()
    ruta = tmp_path / "r.jsonl"
    d, extra = decidir_6040(px, None)
    e = agregar(ruta, d, "h", ahora=_cierre(px.index[-1]), regla=ID_REGLA_6040, extra=extra)
    assert e["regla"] == ID_REGLA_6040 and e["peso_ief"] == pytest.approx(extra["peso_ief"])
    assert leer_registro(ruta)[0]["hash"] == e["hash"]
    otra = px.index[-1] + pd.offsets.BDay(1)
    px2 = pd.concat([px, px.iloc[[-1]].set_axis([otra])])
    d2 = decidir(indice_6040(px2), d.exposicion)
    with pytest.raises(RegistroCorruptoError, match="otra regla"):
        agregar(ruta, d2, "h", ahora=_cierre(otra))


def test_simulacion_reproduce_pesos_registrados(tmp_path):
    px = _px(n_prosp=45)
    ruta = tmp_path / "r.jsonl"
    prosp = px.index[px.index >= pd.Timestamp(INICIO_MUESTRA_PROSPECTIVA)]
    previa = None
    for t in prosp[:-1]:
        d, extra = decidir_6040(px.loc[:t], previa)
        agregar(ruta, d, "h", ahora=_cierre(t), regla=ID_REGLA_6040, extra=extra)
        previa = d.exposicion
    entradas = leer_registro(ruta)
    sim = simular_6040(px, entradas)
    dia = sim["diario"]
    assert len(dia) == len(prosp) - 1
    # La exposición de cada sesión es la registrada el día anterior.
    w = pd.Series({pd.Timestamp(e["fecha_decision"]): e["exposicion"] for e in entradas})
    assert np.allclose(dia["exposicion"].to_numpy(), w.iloc[:len(dia)].to_numpy())
    # Con exposición 1 todo el tiempo, la cartera sería el 60/40 sin regla.
    unos = [{**e, "exposicion": 1.0} for e in entradas]
    s1 = simular_6040(px, unos)["diario"]
    assert np.allclose(s1["r_cartera"], s1["r_60_40"])
    assert sim["metricas"]["sesiones"] == len(dia)


def test_entrada_tardia_no_cuenta(tmp_path):
    px = _px()
    t = px.index[-3]
    d, extra = decidir_6040(px.loc[:t], None)
    tarde = {"regla": ID_REGLA_6040, **d.__dict__, **extra,
             "registrado_en": datetime(t.year, t.month, t.day, 23, tzinfo=UTC).isoformat()}
    siguiente = px.index[-2]
    tarde["registrado_en"] = datetime(siguiente.year, siguiente.month, siguiente.day, 15,
                                      tzinfo=UTC).isoformat()
    assert simular_6040(px, [tarde]) is None
