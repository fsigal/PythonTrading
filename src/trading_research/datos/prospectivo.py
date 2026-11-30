"""Datos de la muestra prospectiva (posteriores a la cuarentena) y su calentamiento.

Es la única vía para leer datos posteriores a 2022 y solo la usa el motor
diario de paper trading.

* Muestra prospectiva: desde INICIO_MUESTRA_PROSPECTIVA (2026-10-17).
* Calentamiento (autorizado por el usuario el 30/11/2026): los últimos
  SESIONES_CALENTAMIENTO retornos anteriores a esa fecha, que caen en el test
  bloqueado y la cuarentena. Se usan **solo como insumo** del pronóstico EWMA;
  ninguna métrica ni evaluación se calcula sobre ellos. Nunca se piden a EODHD
  fechas anteriores a INICIO_CALENTAMIENTO y las filas sobrantes anteriores se
  descartan antes de cualquier cálculo.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

from .carga import DatosInvalidosError, _controles
from .particiones import PRIMERA_FECHA_BLOQUEADA, SEGMENTOS

INICIO_MUESTRA_PROSPECTIVA: date = date(2026, 10, 17)
SESIONES_CALENTAMIENTO = 100  # retornos; requieren 101 cierres previos
# 101 sesiones NYSE antes del 2026-10-17 (feriados 25/5, 19/6, 3/7 y 7/9).
INICIO_CALENTAMIENTO: date = date(2026, 5, 26)
_COLUMNAS = ["open", "high", "low", "close", "adjusted_close", "volume"]

# Defensa: el inicio prospectivo debe quedar después de todo segmento bloqueado.
assert all(INICIO_MUESTRA_PROSPECTIVA > s.fin for s in SEGMENTOS)
assert INICIO_CALENTAMIENTO > PRIMERA_FECHA_BLOQUEADA


def precios_desde_json(filas: list[dict]) -> pd.DataFrame:
    """Convierte la respuesta de /api/eod de EODHD y aplica los controles."""
    if not filas:
        raise DatosInvalidosError("EODHD no devolvió filas.")
    df = pd.DataFrame(filas)
    faltan = {"date", *_COLUMNAS} - set(df.columns)
    if faltan:
        raise DatosInvalidosError(f"Faltan columnas: {sorted(faltan)}")
    fechas = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    if fechas.isna().any():
        raise DatosInvalidosError("Hay fechas vacías o con formato inválido.")
    if (fechas.dt.date < INICIO_CALENTAMIENTO).any():
        raise DatosInvalidosError(
            f"Llegaron filas anteriores a {INICIO_CALENTAMIENTO}; se descarta la "
            "descarga completa.")
    df = df[_COLUMNAS].apply(pd.to_numeric, errors="coerce")
    df.index = pd.DatetimeIndex(fechas, name="date")
    df = df.sort_index()
    previas = df.index.date < INICIO_MUESTRA_PROSPECTIVA
    n_previas = int(previas.sum())
    if n_previas < SESIONES_CALENTAMIENTO + 1:
        raise DatosInvalidosError(
            f"Calentamiento incompleto: {n_previas} cierres previos, se requieren "
            f"{SESIONES_CALENTAMIENTO + 1}.")
    # Se conservan exactamente los últimos 101 cierres previos.
    df = df.iloc[n_previas - (SESIONES_CALENTAMIENTO + 1):]
    if not (df.index.date >= INICIO_MUESTRA_PROSPECTIVA).any():
        raise DatosInvalidosError("No hay datos de la muestra prospectiva.")
    _controles(df)
    return df


def descargar_prospectivo(codigo: str = "SPY.US") -> pd.DataFrame:
    """Descarga de EODHD los precios diarios desde INICIO_CALENTAMIENTO."""
    from .universo_eodhd import _get_json  # requiere EODHD_API_TOKEN

    filas = _get_json(f"eod/{codigo}", **{"from": INICIO_CALENTAMIENTO.isoformat()})
    if not isinstance(filas, list):
        raise DatosInvalidosError(f"Respuesta inesperada de EODHD: {type(filas)}")
    return precios_desde_json(filas)
