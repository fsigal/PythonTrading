"""Universo multiactivo con historia extendida por sustitutos (empalme por retornos).

Cada clase usa el ETF desde su primer día y, antes, el retorno de un fondo o
índice sustituto. A los sustitutos que no descuentan gastos (oro spot, índice
GSCI) se les resta el gasto anual del ETF. Todo se lleva al calendario de SPY
tomando el último precio disponible en o antes de cada sesión (el oro spot y
los índices cotizan algunos feriados de EE. UU.).

Las filas desde PRIMERA_FECHA_BLOQUEADA se descartan al leer, antes de usarlas.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..datos.particiones import PRIMERA_FECHA_BLOQUEADA


@dataclass(frozen=True)
class Clase:
    etf: str
    sustituto: str | None
    gasto_sustituto: float  # gasto anual a restar al sustituto (0 si ya es neto)


UNIVERSO: dict[str, Clase] = {
    "SPY": Clase("SPY.US", None, 0.0),
    "EFA": Clase("EFA.US", "VGTSX.US", 0.0),
    "EEM": Clase("EEM.US", "VEIEX.US", 0.0),
    "IEF": Clase("IEF.US", "VFITX.US", 0.0),
    "SHY": Clase("SHY.US", "VFISX.US", 0.0),
    "VNQ": Clase("VNQ.US", "VGSIX.US", 0.0),
    "GLD": Clase("GLD.US", "XAUUSD.FOREX", 0.0040),
    "GSG": Clase("GSG.US", "SPGSCITR.INDX", 0.0075),
}


def leer_ajustado(ruta: str | Path) -> pd.Series:
    """Precio ajustado de un CSV de EODHD (columnas Date, ..., Adjusted_close)."""
    crudo = pd.read_csv(ruta, dtype=str)
    col_fecha = "Date" if "Date" in crudo.columns else "date"
    col_px = "Adjusted_close" if "Adjusted_close" in crudo.columns else "adjusted_close"
    fechas = pd.to_datetime(crudo[col_fecha], format="%Y-%m-%d", errors="coerce")
    if fechas.isna().any():
        raise ValueError(f"{Path(ruta).name}: fechas inválidas.")
    visibles = fechas.dt.date < PRIMERA_FECHA_BLOQUEADA
    px = pd.to_numeric(crudo.loc[visibles, col_px], errors="coerce")
    px.index = pd.DatetimeIndex(fechas[visibles], name="date")
    if px.isna().any() or (px <= 0).any():
        raise ValueError(f"{Path(ruta).name}: precios faltantes o no positivos.")
    if not px.index.is_monotonic_increasing or px.index.has_duplicates:
        raise ValueError(f"{Path(ruta).name}: fechas desordenadas o duplicadas.")
    return px.astype(float)


def al_calendario(px: pd.Series, calendario: pd.DatetimeIndex) -> pd.Series:
    """Último precio en o antes de cada sesión; NaN antes del primer dato."""
    return px.reindex(px.index.union(calendario)).ffill().reindex(calendario)


def empalmar(px_etf: pd.Series, px_sust: pd.Series | None, gasto_anual: float = 0.0,
             sesiones_anio: int = 252) -> pd.Series:
    """Índice de precio empalmado (mismo calendario en ambas series).

    Retornos del sustituto hasta el primer precio del ETF (menos el gasto
    diario), retornos del ETF desde el día siguiente. Base 1 en el primer dato.
    """
    r_etf = px_etf.pct_change()
    if px_sust is None:
        r = r_etf
        inicio = px_etf.first_valid_index()
    else:
        inicio_etf = px_etf.first_valid_index()
        r_s = px_sust.pct_change() - gasto_anual / sesiones_anio
        r = r_s.where(r_s.index <= inicio_etf, r_etf)
        inicio = px_sust.first_valid_index()
    r = r.loc[inicio:].copy()
    r.iloc[0] = 0.0
    if r.isna().any():
        raise ValueError("Hueco en la serie empalmada.")
    return (1.0 + r).cumprod().reindex(px_etf.index)


def cargar_universo(directorio: str | Path) -> pd.DataFrame:
    """Precios empalmados de las 8 clases en el calendario de SPY (hasta 2022)."""
    d = Path(directorio)
    leer = lambda s: leer_ajustado(d / f"{s}.csv")  # noqa: E731
    cal = leer("SPY.US").index
    cols = {}
    for nombre, c in UNIVERSO.items():
        etf = al_calendario(leer(c.etf), cal)
        sust = al_calendario(leer(c.sustituto), cal) if c.sustituto else None
        cols[nombre] = empalmar(etf, sust, c.gasto_sustituto)
    df = pd.DataFrame(cols)
    assert df.index.max().date() < PRIMERA_FECHA_BLOQUEADA
    assert np.all(np.isfinite(df.dropna().to_numpy()))
    return df
