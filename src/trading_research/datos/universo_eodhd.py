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
# El campo Exchange de EODHD es la bolsa ACTUAL (o la última). Muchas empresas que
# cotizaron en la NYSE terminan en PINK/OTC antes de deslistarse, así que filtrar
# por Exchange == "NYSE" reintroduce sesgo de supervivencia. Se descargan todas las
# acciones ordinarias de EE. UU. y los filtros de precio y liquidez definen el
# universo; la bolsa actual queda como atributo para análisis de sensibilidad.
BOLSAS_ACEPTADAS: set[str] | None = None
# Prefiltro de descarga: se conserva un ticker solo si alguna vez tuvo precio ≥ US$ 5
# y volumen en dólares mediano de 63 sesiones ≥ este umbral. Se verifica luego que
# el corte del top 1.000 esté siempre por encima.
LIQUIDEZ_MINIMA_PREFILTRO = 2_000_000
COLUMNAS_MANIFIESTO = ["Code", "estado", "filas", "primera", "ultima", "liquidez_max"]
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
    m = df["Type"].isin(TIPOS_ACEPTADOS)
    if BOLSAS_ACEPTADAS is not None:
        m &= df["Exchange"].isin(BOLSAS_ACEPTADAS)
    df = df[m].copy()
    df["deslistado"] = deslistado
    cols = [c for c in ["Code", "Name", "Exchange", "Type", "Isin", "deslistado"] if c in df]
    return df[cols].reset_index(drop=True)


def lista_simbolos(cache: Path = CACHE_DEFECTO, refrescar: bool = False) -> pd.DataFrame:
    destino = cache / "simbolos_us.csv"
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
    """Precio ajustado, precio bruto y volumen en formato ancho (sesiones × tickers).

    Se descartan filas con fechas bloqueadas y filas con precio no positivo."""
    import numpy as np

    limpios = {}
    for codigo, df in precios.items():
        if df.empty:
            continue
        d = df[["date", "close", "adjusted_close", "volume"]]
        d = d[(d["date"] < pd.Timestamp(PRIMERA_FECHA_BLOQUEADA))
              & (d["close"] > 0) & (d["adjusted_close"] > 0)]
        d = d.drop_duplicates("date", keep="last").sort_values("date")
        if len(d):
            limpios[codigo] = d
    fechas = pd.DatetimeIndex(sorted(set().union(*(set(d["date"]) for d in limpios.values()))))
    cols = sorted(limpios)
    salida = {k: np.full((len(fechas), len(cols)), np.nan) for k in ("adjusted_close", "close", "volume")}
    for j, c in enumerate(cols):
        d = limpios[c]
        pos = fechas.get_indexer(d["date"])
        for k in salida:
            salida[k][pos, j] = d[k].to_numpy(dtype=float)
    return tuple(pd.DataFrame(salida[k], index=fechas, columns=cols)
                 for k in ("adjusted_close", "close", "volume"))


def liquidez_maxima(df: pd.DataFrame, ventana: int = 63, precio_minimo: float = 5.0) -> float:
    """Máximo histórico del volumen en dólares mediano móvil, en días con precio ≥ mínimo."""
    if df.empty:
        return 0.0
    dol = (df["close"] * df["volume"]).rolling(ventana, min_periods=ventana).median()
    dol = dol[df["close"] >= precio_minimo]
    return float(dol.max()) if dol.notna().any() else 0.0


def descargar_universo(simbolos: pd.DataFrame, cache: Path = CACHE_DEFECTO, hilos: int = 16,
                       por_minuto: int = 800, desde: str = "1999-01-01") -> pd.DataFrame:
    """Descarga en paralelo. Guarda solo los tickers que pasan el prefiltro y un
    manifiesto con el estado de cada uno (reanudable)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    manif_ruta = cache / "manifiesto.csv"
    hechos = set(pd.read_csv(manif_ruta)["Code"]) if manif_ruta.exists() else set()
    pendientes = [c for c in simbolos["Code"].unique() if c not in hechos]
    hasta = ultima_fecha_accesible("validacion").isoformat()
    lock = threading.Lock()
    intervalo = 60.0 / por_minuto
    prox = [time.monotonic()]
    filas: list[dict] = []

    def tarea(codigo: str) -> dict:
        with lock:
            espera = prox[0] - time.monotonic()
            prox[0] = max(prox[0], time.monotonic()) + intervalo
        if espera > 0:
            time.sleep(espera)
        try:
            df = pd.DataFrame(_get_json(f"eod/{codigo}.US", **{"from": desde, "to": hasta}))
        except Exception as e:  # 404 u otro: se registra y se sigue
            return {"Code": codigo, "estado": f"error: {e}"[:80]}
        if df.empty:
            return {"Code": codigo, "estado": "vacio"}
        df["date"] = pd.to_datetime(df["date"])
        df = df[df["date"] < pd.Timestamp(PRIMERA_FECHA_BLOQUEADA)]
        liq = liquidez_maxima(df)
        fila = {"Code": codigo, "filas": len(df), "primera": df["date"].min().date() if len(df) else None,
                "ultima": df["date"].max().date() if len(df) else None, "liquidez_max": liq}
        if liq >= LIQUIDEZ_MINIMA_PREFILTRO:
            destino = cache / "eod" / f"{codigo}.csv.gz"
            destino.parent.mkdir(parents=True, exist_ok=True)
            df[["date", "close", "adjusted_close", "volume"]].to_csv(destino, index=False)
            fila["estado"] = "guardado"
        else:
            fila["estado"] = "descartado_prefiltro"
        return fila

    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(hilos) as ex:
        for i, fila in enumerate(ex.map(tarea, pendientes), 1):
            filas.append(fila)
            if i % 500 == 0 or i == len(pendientes):
                nuevo = pd.DataFrame(filas, columns=COLUMNAS_MANIFIESTO)
                nuevo.to_csv(manif_ruta, mode="a", header=not manif_ruta.exists(), index=False)
                filas.clear()
                print(f"{i}/{len(pendientes)}", flush=True)
    return pd.read_csv(manif_ruta)


def cargar_guardados(cache: Path = CACHE_DEFECTO) -> dict[str, pd.DataFrame]:
    manif = pd.read_csv(cache / "manifiesto.csv")
    return {c: pd.read_csv(cache / "eod" / f"{c}.csv.gz", parse_dates=["date"])
            for c in manif.loc[manif["estado"] == "guardado", "Code"]}
