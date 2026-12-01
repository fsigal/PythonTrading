"""Nueve sectores SPDR con historia extendida por fondos Fidelity Select.

Cada sector usa el ETF desde su primer día y, antes, el retorno del fondo
sustituto (precio ajustado por distribuciones, ya neto de gastos). SPY se
extiende con VFINX (Vanguard 500) y solo sirve de referencia. Todo se lleva a un
calendario común (unión de sesiones de las series) con el último precio en o
antes de cada sesión. Las filas desde PRIMERA_FECHA_BLOQUEADA se descartan al leer.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..datos.particiones import PRIMERA_FECHA_BLOQUEADA
from ..rotacion.datos import Clase, al_calendario, empalmar, leer_ajustado

SECTORES: dict[str, Clase] = {
    "XLB": Clase("XLB.US", "FSDPX.US", 0.0),
    "XLE": Clase("XLE.US", "FSENX.US", 0.0),
    "XLF": Clase("XLF.US", "FIDSX.US", 0.0),
    "XLI": Clase("XLI.US", "FSCGX.US", 0.0),
    "XLK": Clase("XLK.US", "FSPTX.US", 0.0),
    "XLP": Clase("XLP.US", "FDFAX.US", 0.0),
    "XLU": Clase("XLU.US", "FSUTX.US", 0.0),
    "XLV": Clase("XLV.US", "FSPHX.US", 0.0),
    "XLY": Clase("XLY.US", "FSRPX.US", 0.0),
}
REFERENCIA: dict[str, Clase] = {"SPY": Clase("SPY.US", "VFINX.US", 0.0)}


def simbolos() -> list[str]:
    return sorted({s for c in {**SECTORES, **REFERENCIA}.values()
                   for s in (c.etf, c.sustituto) if s})


def cargar_sectores(directorio: str | Path) -> pd.DataFrame:
    """Precios empalmados de los 9 sectores y SPY, desde que existen los 9."""
    d = Path(directorio)
    crudos = {s: leer_ajustado(d / f"{s}.csv") for s in simbolos()}
    cal = pd.DatetimeIndex(sorted(set().union(*(set(x.index) for x in crudos.values()))))
    inicio = max(crudos[c.sustituto].index[0] for c in SECTORES.values())
    cal = cal[cal >= inicio]
    cols = {}
    for nombre, c in {**SECTORES, **REFERENCIA}.items():
        etf = al_calendario(crudos[c.etf], cal)
        sust = al_calendario(crudos[c.sustituto], cal)
        cols[nombre] = empalmar(etf, sust, c.gasto_sustituto)
    df = pd.DataFrame(cols)
    assert df.index.max().date() < PRIMERA_FECHA_BLOQUEADA
    assert np.all(np.isfinite(df.to_numpy()))
    return df
