"""Cartera elegida el 01/12/2026 (opción 2): 60/40 SPY/IEF con la regla V1 encima.

* Parte de riesgo: 60% SPY y 40% IEF.
* Regla V1 sin cambios (EWMA λ 0,94, objetivo 15%, tope 1, banda 0,10) aplicada
  a un índice 60/40 de pesos fijos diarios. La exposición w es la fracción del
  capital en la parte de riesgo; el resto queda en efectivo.
* Pesos objetivo: SPY 0,6·w, IEF 0,4·w, efectivo 1 − w.
* Se rebalancea a esos pesos cuando la regla cambia w (fuera de la banda) y en
  la primera sesión de cada mes (vuelve a 60/40 si los precios lo desviaron).

En la comparación de scripts/comparar_opcion2.py (1998–2022, descriptiva) esta
cartera tuvo la menor caída máxima (−26%) con ~2 cambios de w por año.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..backtest import metricas as m
from ..rotacion import ejecutar_pesos
from .regla import Decision, decidir
from .simulacion import COSTO_BPS, SLIPPAGE_BPS, validar_plazos

ID_REGLA_6040 = "V1-6040"
PESOS_RIESGO = {"SPY": 0.6, "IEF": 0.4}
ACTIVOS = list(PESOS_RIESGO)


def _alinear(px: pd.DataFrame) -> pd.DataFrame:
    faltan = set(ACTIVOS) - set(px.columns)
    if faltan:
        raise ValueError(f"Faltan precios de {sorted(faltan)}.")
    px = px[ACTIVOS].astype(float)
    if px.isna().any().any():
        raise ValueError("SPY e IEF deben tener las mismas sesiones (hay faltantes).")
    return px


def indice_6040(px: pd.DataFrame) -> pd.Series:
    """Valor de un índice 60/40 con pesos fijos diarios (base 1)."""
    r = _alinear(px).pct_change().iloc[1:]
    rp = sum(w * r[a] for a, w in PESOS_RIESGO.items())
    return pd.concat([pd.Series([1.0], index=px.index[:1]), (1 + rp).cumprod()])


def es_primera_sesion_del_mes(indice: pd.DatetimeIndex, fecha: pd.Timestamp) -> bool:
    i = indice.get_loc(fecha)
    return i > 0 and indice[i - 1].month != fecha.month


def decidir_6040(px: pd.DataFrame, exposicion_previa: float | None) -> tuple[Decision, dict]:
    """Decisión V1 sobre el índice 60/40 y pesos objetivo por activo."""
    px = _alinear(px)
    d = decidir(indice_6040(px), exposicion_previa)
    fecha = px.index[-1]
    rebalanceo = d.accion != "mantener" or es_primera_sesion_del_mes(px.index, fecha)
    extra = {"peso_spy": PESOS_RIESGO["SPY"] * d.exposicion,
             "peso_ief": PESOS_RIESGO["IEF"] * d.exposicion,
             "peso_efectivo": 1.0 - d.exposicion,
             "rebalancear": bool(rebalanceo)}
    return d, extra


def _objetivos(px: pd.DataFrame, w: pd.Series) -> pd.DataFrame:
    """Pesos objetivo en las fechas en que la cartera se rebalancea."""
    fechas = [t for i, t in enumerate(w.index)
              if i == 0 or abs(w.iloc[i] - w.iloc[i - 1]) > 1e-12
              or es_primera_sesion_del_mes(px.index, t)]
    ws = w.loc[fechas]
    return pd.DataFrame({"SPY": PESOS_RIESGO["SPY"] * ws, "IEF": PESOS_RIESGO["IEF"] * ws,
                         "EFECTIVO": 1.0 - ws}, index=ws.index)


def simular_6040(px: pd.DataFrame, entradas: list[dict]) -> dict | None:
    """Cartera simulada con las recomendaciones registradas a tiempo, contra un
    60/40 sin regla (rebalanceo el primer día de cada mes) y SPY comprar y mantener."""
    px = _alinear(px)
    marcadas = validar_plazos(entradas, px.index)
    validas = [e for e in marcadas if e["valida"]]
    if not validas:
        return None
    w_reg = pd.Series({pd.Timestamp(e["fecha_decision"]): e["exposicion"] for e in validas})
    inicio = w_reg.index[0]
    p = px.loc[inicio:].assign(EFECTIVO=1.0)
    w = w_reg.reindex(p.index).ffill()
    if len(p) < 2:
        diario = pd.DataFrame(columns=["exposicion", "costo", "r_cartera", "valor_cartera",
                                       "r_60_40", "valor_60_40", "r_spy", "valor_spy"])
    else:
        cart = ejecutar_pesos(p, _objetivos(p, w), COSTO_BPS, SLIPPAGE_BPS)
        base = ejecutar_pesos(p, _objetivos(p, pd.Series(1.0, index=p.index)),
                              COSTO_BPS, SLIPPAGE_BPS)
        spy = ejecutar_pesos(p, pd.DataFrame({"SPY": 1.0, "IEF": 0.0, "EFECTIVO": 0.0},
                                             index=p.index[:1]), COSTO_BPS, SLIPPAGE_BPS)
        diario = pd.DataFrame({
            "exposicion": w.shift(1).loc[cart.index],
            "costo": cart["costo"], "r_cartera": cart["r_estrategia"],
            "valor_cartera": cart["valor"],
            "r_60_40": base["r_estrategia"], "valor_60_40": base["valor"],
            "r_spy": spy["r_estrategia"], "valor_spy": spy["valor"]})
    return {"inicio": inicio.date().isoformat(), "diario": diario, "entradas": marcadas,
            "metricas": metricas_6040(diario)}


def metricas_6040(diario: pd.DataFrame) -> dict:
    n = len(diario)
    out = {"sesiones": n}
    for nombre, col in (("cartera", "r_cartera"), ("60_40", "r_60_40"), ("spy", "r_spy")):
        r = diario[col].astype(float)
        res = {"retorno_acumulado": float(np.prod(1 + r) - 1) if n else 0.0}
        if n >= 2:
            res["drawdown_maximo"] = m.drawdown_maximo(r)
        if n >= 63:
            res.update(volatilidad=m.volatilidad_anual(r), sharpe=m.sharpe(r))
        out[nombre] = res
    if n:
        out["exposicion_media"] = float(diario["exposicion"].mean())
        out["costos_acumulados"] = float(diario["costo"].sum())
    return out
