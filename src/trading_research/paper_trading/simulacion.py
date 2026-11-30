"""Cartera simulada (paper trading) a partir del registro prospectivo.

Solo usa exposiciones registradas a tiempo. Para cada sesión s posterior a la
primera recomendación, la posición es la de la última recomendación válida con
fecha_decision < s (si un día falta, la cartera no opera). Convenciones del
motor de backtesting: entra con el cierre de la fecha de decisión, retornos
simples del ajustado, costos 0,10% + slippage 0,05% sobre |Δw|, efectivo sin
rendimiento. Buy & Hold entra el mismo día y paga el mismo costo de entrada.
"""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd

from ..backtest import ejecutar
from ..backtest import metricas as m
from .registro import apertura

COSTO_BPS = 10.0
SLIPPAGE_BPS = 5.0


def validar_plazos(entradas: list[dict], sesiones: pd.DatetimeIndex) -> list[dict]:
    """Marca cada entrada como válida si se registró antes de la apertura de la
    sesión siguiente real (según las fechas de precios disponibles)."""
    dias = [d.date() for d in sesiones]
    salida = []
    for e in entradas:
        f = date.fromisoformat(e["fecha_decision"])
        siguientes = [d for d in dias if d > f]
        registrado = datetime.fromisoformat(e["registrado_en"])
        if f not in dias:
            valida, motivo = False, "fecha sin precio"
        elif not siguientes:
            valida, motivo = True, "pendiente (aún no hay sesión siguiente)"
        elif registrado < apertura(siguientes[0]):
            valida, motivo = True, "a tiempo"
        else:
            valida, motivo = False, "registrada después de la apertura siguiente"
        salida.append({**e, "valida": valida, "motivo": motivo})
    return salida


def simular(precios_ajustados: pd.Series, entradas: list[dict]) -> dict | None:
    """Devuelve las series diarias de la cartera y de Buy & Hold, y sus métricas."""
    marcadas = validar_plazos(entradas, precios_ajustados.index)
    validas = [e for e in marcadas if e["valida"]]
    if not validas:
        return None
    w_reg = pd.Series({pd.Timestamp(e["fecha_decision"]): e["exposicion"] for e in validas})
    inicio = w_reg.index[0]
    p = precios_ajustados.loc[inicio:].astype(float)
    w = w_reg.reindex(p.index).ffill()
    estrategia = ejecutar(p, w, COSTO_BPS, SLIPPAGE_BPS)
    bh = ejecutar(p, pd.Series(1.0, index=p.index), COSTO_BPS, SLIPPAGE_BPS)
    diario = pd.DataFrame({
        "r_spy": estrategia["r_activo"],
        "posicion": estrategia["posicion"],
        "costo": estrategia["costo"],
        "r_cartera": estrategia["r_estrategia"],
        "valor_cartera": estrategia["valor"],
        "r_buy_hold": bh["r_estrategia"],
        "valor_buy_hold": bh["valor"],
    })
    return {"inicio": inicio.date().isoformat(), "diario": diario,
            "entradas": marcadas, "metricas": metricas(diario)}


def metricas(diario: pd.DataFrame) -> dict:
    n = len(diario)
    out = {"sesiones": n}
    for nombre, col in (("cartera", "r_cartera"), ("buy_hold", "r_buy_hold")):
        r = diario[col]
        res = {"retorno_acumulado": float(np.prod(1 + r) - 1) if n else 0.0}
        if n >= 2:
            res["drawdown_maximo"] = m.drawdown_maximo(r)
        # Sharpe y volatilidad anualizados no dicen nada con pocas sesiones.
        if n >= 63:
            res.update(volatilidad=m.volatilidad_anual(r), sharpe=m.sharpe(r))
        out[nombre] = res
    if n:
        out["exposicion_media"] = float(diario["posicion"].mean())
        out["costos_acumulados"] = float(diario["costo"].sum())
    return out
