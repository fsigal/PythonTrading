"""Backtest diario de una cartera con rebalanceo en fechas dadas.

Convención: los pesos objetivo decididos al cierre de t se fijan a ese cierre
(precio de t) y la cartera gana desde t+1. Entre rebalanceos los pesos derivan
con los precios. El costo (costo + slippage) se cobra sobre Σ|w_objetivo −
w_derivado| y se descuenta del retorno de t+1 (igual que el motor de un activo:
la orden se ejecuta al cierre y su costo aparece en el día siguiente).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ejecutar_pesos(px: pd.DataFrame, pesos_objetivo: pd.DataFrame, costo_bps: float,
                   slippage_bps: float, inicio: str | pd.Timestamp | None = None,
                   fin: str | pd.Timestamp | None = None) -> pd.DataFrame:
    """Devuelve r_estrategia, turnover, costo y valor por sesión (desde la sesión
    siguiente al primer rebalanceo con pesos válidos y en [inicio, fin])."""
    objetivo = pesos_objetivo.dropna(how="any")
    if objetivo.empty:
        raise ValueError("No hay pesos válidos.")
    if not np.allclose(objetivo.sum(axis=1), 1.0):
        raise ValueError("Los pesos objetivo deben sumar 1.")
    if (objetivo < -1e-12).any().any():
        raise ValueError("Pesos negativos.")
    cols = list(objetivo.columns)
    px = px[cols]
    r = px.pct_change()
    fechas = px.index
    if inicio is not None:
        # El rebalanceo vigente al inicio es el último decidido antes de él.
        previos = objetivo.index[objetivo.index < pd.Timestamp(inicio)]
        if len(previos) == 0:
            raise ValueError("No hay decisión anterior al inicio.")
        objetivo = objetivo.loc[previos[-1]:]
    if fin is not None:
        objetivo = objetivo.loc[:pd.Timestamp(fin)]
        fechas = fechas[fechas <= pd.Timestamp(fin)]
    c = (costo_bps + slippage_bps) / 1e4
    sesiones = fechas[fechas >= objetivo.index[0]]
    dec = objetivo.reindex(sesiones)
    hay = dec.notna().all(axis=1).to_numpy()
    dec = dec.to_numpy()
    ret = r.reindex(sesiones).to_numpy()
    w = np.zeros(len(cols))
    costo_pend = tov_pend = 0.0
    salida = []
    for i, d in enumerate(sesiones):
        if i > 0:
            con_peso = w > 0
            if np.isnan(ret[i][con_peso]).any():
                raise ValueError(f"Retorno faltante en {d.date()} para un activo con peso.")
            ri = np.where(con_peso, ret[i], 0.0)
            rp = float(w @ ri)
            w = w * (1 + ri) / (1 + rp)
            salida.append((d, rp - costo_pend, costo_pend, tov_pend))
            costo_pend = tov_pend = 0.0
        if hay[i]:
            tov_pend = float(np.abs(dec[i] - w).sum())
            costo_pend = tov_pend * c
            w = dec[i].copy()
    df = pd.DataFrame(salida, columns=["date", "r_estrategia", "costo", "turnover"]).set_index("date")
    if inicio is not None:
        df = df.loc[pd.Timestamp(inicio):]
    df["valor"] = (1 + df["r_estrategia"]).cumprod()
    return df
