"""Descarga y caché del universo de acciones de la NYSE desde EODHD, con deslistadas.

* Lista de símbolos: /api/exchange-symbol-list/US, una vez con delisted=0 y otra
  con delisted=1. Se conservan Exchange == "NYSE" y Type == "Common Stock".
* Precios: /api/eod/{CODE}.US con `to` = 2022-12-31. Nunca se piden fechas
  bloqueadas, así que ni siquiera se descargan.
* La API key se lee de la variable de entorno EODHD_API_TOKEN y no se guarda.
* La caché (CSV comprimido por ticker) vive fuera del repo: por defecto en
  ./data/eodhd, que está en .gitignore (licencia de uso personal).
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from .particiones import PRIMERA_FECHA_BLOQUEADA, ultima_fecha_accesible

URL_BASE = "https://eodhd.com/api"
TIPOS_ACEPTADOS = {"Common Stock"}
BOLSAS_ACEPTADAS = {"NYSE"}
CACHE_DEFECTO = Path("data/eodhd")


def _token() -> str:
    t = os.environ.get("EODHD_API_TOKEN")
    if not t:
        raise RuntimeError("Falta la variable de entorno EODHD_API_TOKEN.")
    return t


def _get_json(ruta: str, **params) -> object:
    params = {**params, "api_token": _token(), "fmt": "json"}
    url = f"{URL_BASE}/{ruta}?{urllib.parse.urlencode(params)}"
    for intento in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return json.loads(resp.read())
        except Exception:
            if intento == 3:
                raise
            time.sleep(2 ** intento)
    raise AssertionError("inalcanzable")


def filtrar_simbolos(simbolos: list[dict], deslistado: bool) -> pd.DataFrame:
    df = pd.DataFrame(simbolos)
    if df.empty:
        return pd.DataFrame(columns=["Code", "Name", "Exchange", "Type", "Isin", "deslistado"])
    df = df[df["Exchange"].isin(BOLSAS_ACEPTADAS) & df["Type"].isin(TIPOS_ACEPTADOS)].copy()
    df["deslistado"] = deslistado
    cols = [c for c in ["Code", "Name", "Exchange", "Type", "Isin", "deslistado"] if c in df]
    return df[cols].reset_index(drop=True)


def lista_simbolos(cache: Path = CACHE_DEFECTO, refrescar: bool = False) -> pd.DataFrame:
    destino = cache / "simbolos_nyse.csv"
    if destino.exists() and not refrescar:
        return pd.read_csv(destino)
    partes = [filtrar_simbolos(_get_json("exchange-symbol-list/US", delisted=d), bool(d))
              for d in (0, 1)]
    df = pd.concat(partes, ignore_index=True).drop_duplicates(subset=["Code", "deslistado"])
    cache.mkdir(parents=True, exist_ok=True)
    df.to_csv(destino, index=False)
    return df


def descargar_precios(codigo: str, cache: Path = CACHE_DEFECTO, desde: str = "1999-01-01",
                      refrescar: bool = False) -> pd.DataFrame:
    destino = cache / "eod" / f"{codigo}.csv.gz"
    if destino.exists() and not refrescar:
        return pd.read_csv(destino, parse_dates=["date"])
    hasta = ultima_fecha_accesible("validacion").isoformat()
    datos = _get_json(f"eod/{codigo}.US", **{"from": desde, "to": hasta})
    df = pd.DataFrame(datos)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"])
        df = df[df["date"] < pd.Timestamp(PRIMERA_FECHA_BLOQUEADA)]
    destino.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(destino, index=False)
    return df


def armar_paneles(precios: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Precio ajustado, precio bruto y volumen en formato ancho (sesiones × tickers)."""
    largos = []
    for codigo, df in precios.items():
        if df.empty:
            continue
        d = df[["date", "close", "adjusted_close", "volume"]].copy()
        d["ticker"] = codigo
        largos.append(d)
    largo = pd.concat(largos, ignore_index=True)
    largo = largo[largo["date"] < pd.Timestamp(PRIMERA_FECHA_BLOQUEADA)]
    largo = largo[(largo["close"] > 0) & (largo["adjusted_close"] > 0)]
    ancho = largo.pivot_table(index="date", columns="ticker",
                              values=["adjusted_close", "close", "volume"], aggfunc="last")
    ancho = ancho.sort_index()
    return ancho["adjusted_close"], ancho["close"], ancho["volume"]
