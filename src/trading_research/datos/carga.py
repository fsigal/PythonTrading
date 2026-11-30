"""Carga del snapshot diario de EODHD con controles de integridad.

Filosofía fail-closed (sección 8.3): ante una inconsistencia crítica se lanza
una excepción en lugar de continuar.

Las filas a partir de PRIMERA_FECHA_BLOQUEADA se descartan inmediatamente
después de interpretar la columna de fecha, antes de cualquier control o
cálculo. Los controles de calidad se aplican solo a las filas accesibles.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from .particiones import PRIMERA_FECHA_BLOQUEADA, ultima_fecha_accesible

COLUMNAS_EODHD = ["date", "open", "high", "low", "close", "adjusted_close", "volume"]


class DatosInvalidosError(ValueError):
    """Los datos no superaron un control de integridad."""


def sha256_archivo(ruta: str | Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def cargar_eodhd(
    ruta: str | Path,
    hasta_segmento: str = "validacion",
    sha256_esperado: str | None = None,
) -> pd.DataFrame:
    """Lee el CSV de EODHD y devuelve solo las filas hasta el segmento pedido.

    Parameters
    ----------
    ruta: archivo CSV con las columnas de EODHD.
    hasta_segmento: "desarrollo" o "validacion". Pedir un segmento bloqueado
        lanza MuestraBloqueadaError.
    sha256_esperado: si se indica, el archivo debe tener exactamente esa huella.
    """
    fin = ultima_fecha_accesible(hasta_segmento)  # falla si está bloqueado
    assert fin < PRIMERA_FECHA_BLOQUEADA

    ruta = Path(ruta)
    if sha256_esperado is not None:
        real = sha256_archivo(ruta)
        if real != sha256_esperado.lower():
            raise DatosInvalidosError(
                f"SHA256 no coincide para {ruta.name}: {real} != {sha256_esperado}"
            )

    crudo = pd.read_csv(ruta, dtype=str)
    if list(crudo.columns) != COLUMNAS_EODHD:
        raise DatosInvalidosError(f"Columnas inesperadas: {list(crudo.columns)}")

    fechas = pd.to_datetime(crudo["date"], format="%Y-%m-%d", errors="coerce")
    if fechas.isna().any():
        raise DatosInvalidosError("Hay fechas vacías o con formato inválido.")

    # Bloqueo: se descartan las filas posteriores antes de convertir precios.
    visibles = crudo.loc[fechas.dt.date <= fin].copy()
    del crudo
    visibles.index = pd.DatetimeIndex(fechas.loc[visibles.index], name="date")
    visibles = visibles.drop(columns="date")

    df = visibles.apply(pd.to_numeric, errors="coerce")
    _controles(df)
    if df.index.max().date() >= PRIMERA_FECHA_BLOQUEADA:  # defensa redundante
        raise DatosInvalidosError("Se filtraron fechas bloqueadas.")
    return df


def _controles(df: pd.DataFrame) -> None:
    if df.empty:
        raise DatosInvalidosError("No hay observaciones accesibles.")
    if df.isna().any().any():
        cols = df.columns[df.isna().any()].tolist()
        raise DatosInvalidosError(f"Valores faltantes o no numéricos en {cols}.")
    if not df.index.is_monotonic_increasing:
        raise DatosInvalidosError("Las fechas no están en orden creciente.")
    if df.index.has_duplicates:
        raise DatosInvalidosError("Hay fechas duplicadas.")
    precios = df[["open", "high", "low", "close", "adjusted_close"]]
    if (precios <= 0).any().any():
        raise DatosInvalidosError("Hay precios no positivos.")
    if (df["volume"] < 0).any():
        raise DatosInvalidosError("Hay volúmenes negativos.")
    if ((df["high"] < df[["open", "close", "low"]].max(axis=1)) |
            (df["low"] > df[["open", "close", "high"]].min(axis=1))).any():
        raise DatosInvalidosError("Hay barras con high/low inconsistentes.")
    if df.index.dayofweek.isin([5, 6]).any():
        raise DatosInvalidosError("Hay observaciones en fin de semana.")


def retornos_log(df: pd.DataFrame, columna: str = "adjusted_close") -> pd.Series:
    """Retorno logarítmico diario r_t = log(P_t / P_{t-1})."""
    r = np.log(df[columna]).diff().dropna()
    r.name = "r"
    return r
