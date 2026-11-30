"""Motor diario y paper trading con datos sintéticos (no usa EODHD)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from trading_research.datos import DatosInvalidosError
from trading_research.datos.prospectivo import (INICIO_CALENTAMIENTO,
                                                INICIO_MUESTRA_PROSPECTIVA,
                                                precios_desde_json)
from trading_research.gobernanza import ESTADO_OPERATIVO, exigir_autorizacion
from trading_research.paper_trading import (RegistroCorruptoError, RegistroFueraDePlazoError,
                                            agregar, decidir, leer_registro, simular)
from trading_research.paper_trading.regla import BANDA, OBJETIVO, TOPE
from trading_research.riesgo import exposicion_vol_target
from trading_research.volatilidad.ewma import ewma_varianza

UTC = timezone.utc


def _precios(n_prosp: int = 30, semilla: int = 1, n_previas: int = 101) -> pd.Series:
    rng = np.random.default_rng(semilla)
    previas = pd.bdate_range(end=pd.Timestamp(INICIO_MUESTRA_PROSPECTIVA) - pd.Timedelta(days=1),
                             periods=n_previas)
    prosp = pd.bdate_range(start=INICIO_MUESTRA_PROSPECTIVA, periods=n_prosp)
    idx = previas.append(prosp)
    r = rng.normal(0.0003, 0.012, len(idx))
    return pd.Series(500 * np.exp(np.cumsum(r)), index=idx, name="adjusted_close")


def _json(p: pd.Series) -> list[dict]:
    return [{"date": d.date().isoformat(), "open": v, "high": v * 1.01, "low": v * 0.99,
             "close": v, "adjusted_close": v, "volume": 1000} for d, v in p.items()]


def _al_cierre(fecha: pd.Timestamp) -> datetime:
    return datetime(fecha.year, fecha.month, fecha.day, 23, 0, tzinfo=UTC)


# ---------- datos ----------

def test_rechaza_filas_anteriores_al_calentamiento():
    p = _precios()
    filas = _json(p)
    filas.insert(0, {**filas[0], "date": "2026-05-22"})
    assert pd.Timestamp("2026-05-22").date() < INICIO_CALENTAMIENTO
    with pytest.raises(DatosInvalidosError):
        precios_desde_json(filas)


def test_conserva_exactamente_101_cierres_previos():
    p = _precios(n_previas=101)
    sobrante = _json(p)
    df = precios_desde_json(sobrante)
    assert (df.index.date < INICIO_MUESTRA_PROSPECTIVA).sum() == 101
    with pytest.raises(DatosInvalidosError, match="Calentamiento incompleto"):
        precios_desde_json(_json(_precios(n_previas=90)))


# ---------- regla ----------

def test_decidir_reproduce_la_regla_del_backtest():
    """Paso a paso, la regla diaria da lo mismo que exposicion_vol_target (V1)."""
    p = _precios(n_prosp=60)
    r = np.log(p).diff().dropna()
    previa, ws, hs, fechas = None, [], [], []
    for k in range(101 + 20, len(p) + 1):
        sub = p.iloc[:k]
        d = decidir(sub, previa)
        x = r.iloc[:k - 1].to_numpy()
        h = ewma_varianza(x, np.var(x, ddof=1))[-1]
        assert d.h_siguiente == pytest.approx(h, rel=1e-12)
        hs.append(h)
        fechas.append(sub.index[-1])
        ws.append(d.exposicion)
        previa = d.exposicion
    esperado = exposicion_vol_target(pd.Series(hs, index=fechas), OBJETIVO, TOPE, BANDA)
    np.testing.assert_allclose(ws, esperado.to_numpy(), rtol=1e-12)


def test_tope_sin_apalancamiento_y_accion():
    p = _precios()
    d = decidir(p, None)
    assert 0 < d.exposicion <= 1.0
    assert d.accion == "comprar"
    d2 = decidir(p, d.exposicion + BANDA / 2)  # dentro de la banda
    assert d2.accion == "mantener" and d2.exposicion == d.exposicion + BANDA / 2


# ---------- registro ----------

def test_registro_encadenado_idempotente_y_a_prueba_de_cambios(tmp_path):
    ruta = tmp_path / "reg.jsonl"
    p = _precios()
    for k in (len(p) - 2, len(p) - 1, len(p)):
        sub = p.iloc[:k]
        vigente = leer_registro(ruta)[-1]["exposicion"] if leer_registro(ruta) else None
        e = agregar(ruta, decidir(sub, vigente), "x", ahora=_al_cierre(sub.index[-1]))
        assert e is not None
    assert agregar(ruta, decidir(p, leer_registro(ruta)[-1]["exposicion"]), "x",
                   ahora=_al_cierre(p.index[-1])) is None
    assert len(leer_registro(ruta)) == 3

    lineas = ruta.read_text().splitlines()
    e = json.loads(lineas[1])
    e["exposicion"] = 1.0
    lineas[1] = json.dumps(e, sort_keys=True)
    ruta.write_text("\n".join(lineas) + "\n")
    with pytest.raises(RegistroCorruptoError):
        leer_registro(ruta)


def test_no_registra_despues_de_la_apertura_siguiente(tmp_path):
    p = _precios()
    f = p.index[-1]  # día hábil
    siguiente = f + pd.offsets.BDay(1)
    tarde = datetime(siguiente.year, siguiente.month, siguiente.day, 15, 0, tzinfo=UTC)  # 10:00 NY
    with pytest.raises(RegistroFueraDePlazoError):
        agregar(tmp_path / "r.jsonl", decidir(p, None), "x", ahora=tarde)


# ---------- simulación ----------

def test_simulacion_usa_solo_lo_registrado_y_cobra_costos(tmp_path):
    ruta = tmp_path / "reg.jsonl"
    p = _precios(n_prosp=40)
    inicio = 101 + 25
    for k in range(inicio, len(p)):
        if k == inicio + 3:
            continue  # día sin correr: la cartera mantiene la posición
        sub = p.iloc[:k]
        reg = leer_registro(ruta)
        agregar(ruta, decidir(sub, reg[-1]["exposicion"] if reg else None), "x",
                ahora=_al_cierre(sub.index[-1]))
    entradas = leer_registro(ruta)
    sim = simular(p, entradas)
    d = sim["diario"]
    assert sim["inicio"] == entradas[0]["fecha_decision"]
    assert d.index[0] > pd.Timestamp(INICIO_MUESTRA_PROSPECTIVA)
    w0 = entradas[0]["exposicion"]
    assert d["posicion"].iloc[0] == pytest.approx(w0)
    assert d["costo"].iloc[0] == pytest.approx(w0 * 15 / 10_000)
    assert d["r_buy_hold"].iloc[0] == pytest.approx(d["r_spy"].iloc[0] - 15 / 10_000)
    faltante = p.index[inicio + 3 - 1]
    pos_sig = d["posicion"].loc[d.index > faltante].iloc[0]
    assert pos_sig == pytest.approx(d["posicion"].loc[faltante])
    assert all(e["valida"] for e in sim["entradas"])


def test_gobernanza_paper_si_broker_no():
    exigir_autorizacion("paper_trading")
    assert ESTADO_OPERATIVO["broker_execution"] == "DISABLED"
    assert ESTADO_OPERATIVO["signal_eligible"] is False


def test_inicio_no_autorizado_no_se_puede_pedir():
    from datetime import date
    with pytest.raises(PermissionError):
        precios_desde_json(_json(_precios()), inicio_muestra=date(2026, 6, 2))
