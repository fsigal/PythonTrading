"""Backtest mensual de carteras de sección cruzada, solo largos, equiponderadas.

Cronología (sin anticipación):
  * Rebalanceo al cierre de la primera sesión de cada mes (posición `a`).
  * La señal y la elegibilidad usan datos hasta la sesión anterior (`a − 1`).
  * Se mantiene hasta el cierre del siguiente rebalanceo (`b`).

Deslistados (sin sesgo de supervivencia):
  * Si una acción deja de cotizar para siempre dentro del período, su retorno es
    el del último precio por (1 + retorno de deslistado) y el valor pasa a
    efectivo hasta el siguiente rebalanceo.
  * Un hueco de datos con cotizaciones posteriores no se trata como deslistado:
    se usa el último precio válido del período.

Costos: (costo + slippage) × Σ|w_nuevo − w_derivado| en cada rebalanceo, igual
que el motor diario (10 pb + 5 pb por defecto).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from ..datos.particiones import PRIMERA_FECHA_BLOQUEADA, MuestraBloqueadaError, limite_lectura
from .universo import ReglasUniverso, elegibles

COSTO_DEFECTO = 0.0010
SLIPPAGE_DEFECTO = 0.0005
RETORNO_DESLISTADO_DEFECTO = -0.30  # Regla conservadora a la Shumway (1997).
PERIODOS_ANIO = 12


@dataclass
class Panel:
    """Datos diarios en formato ancho (sesiones × tickers). NaN = no cotiza."""

    precio_ajustado: pd.DataFrame
    precio_bruto: pd.DataFrame
    volumen: pd.DataFrame
    # Retorno de deslistado por ticker (p. ej. 0 para fusiones en efectivo).
    retorno_deslistado: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    retorno_deslistado_defecto: float = RETORNO_DESLISTADO_DEFECTO

    def __post_init__(self) -> None:
        idx = self.precio_ajustado.index
        if not isinstance(idx, pd.DatetimeIndex) or not idx.is_monotonic_increasing:
            raise ValueError("El índice debe ser un DatetimeIndex creciente.")
        if idx.max().date() > limite_lectura():
            raise MuestraBloqueadaError(
                f"El panel tiene fechas desde {PRIMERA_FECHA_BLOQUEADA}: segmento bloqueado (B04)."
            )
        cols = self.precio_ajustado.columns
        for nombre in ("precio_bruto", "volumen"):
            df = getattr(self, nombre)
            if not df.index.equals(idx) or not df.columns.equals(cols):
                raise ValueError(f"{nombre} no está alineado con precio_ajustado.")
        # Última sesión con precio de cada ticker (define el deslistado).
        valido = self.precio_ajustado.notna().to_numpy()
        n = valido.shape[0]
        ult = np.where(valido.any(axis=0), n - 1 - np.argmax(valido[::-1], axis=0), -1)
        self._ultima_pos = pd.Series(ult, index=cols)

    def retorno_deslistado_de(self, ticker: str) -> float:
        return float(self.retorno_deslistado.get(ticker, self.retorno_deslistado_defecto))


def fechas_rebalanceo(fechas: pd.DatetimeIndex, desde: str | None = None,
                      hasta: str | None = None) -> list[int]:
    """Posiciones de la primera sesión de cada mes dentro de [desde, hasta]."""
    s = pd.Series(np.arange(len(fechas)), index=fechas)
    primeras = s.groupby(fechas.to_period("M")).first().to_numpy()
    f = fechas[primeras]
    m = np.ones(len(primeras), dtype=bool)
    if desde is not None:
        m &= f >= pd.Timestamp(desde)
    if hasta is not None:
        m &= f <= pd.Timestamp(hasta)
    return [int(p) for p in primeras[m] if p > 0]


Selector = Callable[[int, pd.Index], pd.Index]


@dataclass
class ResultadoCartera:
    periodos: pd.DataFrame  # una fila por mes

    @property
    def r_neto(self) -> pd.Series:
        return self.periodos["r_neto"]

    def resumen(self, rf_anual: float = 0.03) -> dict:
        r = self.r_neto.to_numpy()
        rf = (1 + rf_anual) ** (1 / PERIODOS_ANIO) - 1
        ex = r - rf
        valor = np.cumprod(1 + r)
        pico = np.maximum.accumulate(np.concatenate([[1.0], valor]))[1:]
        return {
            "desde": str(self.periodos.index.min().date()),
            "hasta": str(self.periodos["fin"].max().date()),
            "meses": int(len(r)),
            "cagr": float(valor[-1] ** (PERIODOS_ANIO / len(r)) - 1),
            "volatilidad": float(np.std(r, ddof=1) * np.sqrt(PERIODOS_ANIO)),
            "sharpe": float(ex.mean() / ex.std(ddof=1) * np.sqrt(PERIODOS_ANIO)),
            "drawdown_maximo": float((valor / pico - 1).min()),
            "turnover_anual": float(self.periodos["turnover"].mean() * PERIODOS_ANIO),
            "costo_anual": float(self.periodos["costo"].mean() * PERIODOS_ANIO),
            "acciones_promedio": float(self.periodos["n_acciones"].mean()),
            "deslistadas": int(self.periodos["n_deslistadas"].sum()),
        }


def calcular_elegibles(panel: Panel, rebalanceos: list[int],
                       reglas: ReglasUniverso = ReglasUniverso()) -> dict[int, pd.Index]:
    return {a: elegibles(panel.precio_ajustado, panel.precio_bruto, panel.volumen, a - 1, reglas)
            for a in rebalanceos}


def selector_por_senal(panel: Panel, senal: Callable[..., pd.Series], fraccion: float = 0.1,
                       **params) -> Selector:
    """Elige la fracción superior de elegibles según la señal calculada en `hasta`."""
    if not 0 < fraccion <= 1:
        raise ValueError("fraccion debe estar en (0, 1].")

    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        puntaje = senal(panel.precio_ajustado, hasta, **params).reindex(univ).dropna()
        if puntaje.empty:
            return pd.Index([])
        k = max(1, int(round(fraccion * len(puntaje))))
        # Desempate determinístico por ticker.
        orden = puntaje.sort_index().sort_values(ascending=False, kind="mergesort")
        return pd.Index(orden.index[:k])

    return seleccionar


def selector_universo(hasta: int, univ: pd.Index) -> pd.Index:
    return univ


def backtest_mensual(panel: Panel, seleccionar: Selector, rebalanceos: list[int],
                     univ_por_fecha: dict[int, pd.Index] | None = None,
                     costo: float = COSTO_DEFECTO, slippage: float = SLIPPAGE_DEFECTO,
                     fin: int | None = None) -> ResultadoCartera:
    """Ejecuta la cartera. `fin` es la posición del cierre del último período
    (por defecto, la última sesión del panel)."""
    if not rebalanceos:
        raise ValueError("Sin fechas de rebalanceo.")
    p = panel.precio_ajustado
    P = p.to_numpy(dtype=float)
    fechas = p.index
    cols = p.columns
    fin = len(fechas) - 1 if fin is None else fin
    if univ_por_fecha is None:
        univ_por_fecha = calcular_elegibles(panel, rebalanceos)
    c = costo + slippage
    w_derivado = pd.Series(dtype=float)
    filas = []
    limites = list(rebalanceos) + [fin]
    for a, b in zip(limites[:-1], limites[1:]):
        if b <= a:
            continue
        sel = seleccionar(a - 1, univ_por_fecha[a])
        idx = cols.get_indexer(sel)
        idx = idx[(idx >= 0) & np.isfinite(P[a, idx])]  # debe cotizar al ejecutar
        tickers = cols[idx]
        w = pd.Series(1.0 / len(idx), index=tickers) if len(idx) else pd.Series(dtype=float)
        turnover = float(w.sub(w_derivado, fill_value=0.0).abs().sum())
        costo_t = c * turnover

        r = np.empty(len(idx))
        n_desl = 0
        for j, i in enumerate(idx):
            if np.isfinite(P[b, i]):
                r[j] = P[b, i] / P[a, i] - 1
                continue
            tramo = P[a : b + 1, i]
            ult = a + int(np.flatnonzero(np.isfinite(tramo))[-1])
            r[j] = P[ult, i] / P[a, i] - 1
            if panel._ultima_pos[cols[i]] == ult:  # no vuelve a cotizar: deslistado
                r[j] = (1 + r[j]) * (1 + panel.retorno_deslistado_de(cols[i])) - 1
                n_desl += 1
        r_bruto = float(np.mean(r)) if len(r) else 0.0
        vivos = np.array([np.isfinite(P[b, i]) for i in idx], dtype=bool)
        w_derivado = (pd.Series(w.to_numpy() * (1 + r) / (1 + r_bruto), index=tickers)[vivos]
                      if len(idx) else pd.Series(dtype=float))
        filas.append({
            "inicio": fechas[a], "fin": fechas[b], "r_bruto": r_bruto, "turnover": turnover,
            "costo": costo_t, "r_neto": (1 + r_bruto) * (1 - costo_t) - 1,
            "n_acciones": len(idx), "n_deslistadas": n_desl,
        })
    return ResultadoCartera(pd.DataFrame(filas).set_index("inicio"))
