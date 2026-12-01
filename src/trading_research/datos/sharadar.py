"""Descarga y carga de las tablas de Sharadar (paso 8, docs/plan_paso8_balances.md).

* La API key se lee de la variable de entorno SHARADAR_API_KEY y viaja en el
  encabezado `x-api-key` (nunca en la URL ni en disco). Si no está, el pedido sale
  sin encabezado por si el entorno lo agrega como secreto de red.
* La descarga masiva (`years=full`) responde 302 a una URL prefirmada en otro
  servidor: la segunda petición sale sin la key.
* Corte duro: al cargar se descarta todo registro posterior al 31/12/2022
  (precios por fecha, balances por fecha de presentación). Nada de 2023+ llega
  al motor.
* Los archivos quedan en `data/sharadar/` (fuera del repo, licencia personal);
  se registra su SHA256 en `manifiesto.json`.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .particiones import PRIMERA_FECHA_BLOQUEADA, limite_lectura

URL_BASE = "https://api.sharadar.com/v1.0"
CACHE_DEFECTO = Path("data/sharadar")
TABLAS = ("tickers", "stocks", "fundamentals", "actions", "daily")
ULTIMA_FECHA = pd.Timestamp(PRIMERA_FECHA_BLOQUEADA) - pd.Timedelta(days=1)


def _ultima() -> pd.Timestamp:
    """Corte vigente: ULTIMA_FECHA salvo apertura autorizada (paso 9)."""
    return pd.Timestamp(limite_lectura())

# Categorías de `tickers` que cuentan como acción ordinaria de EE. UU. (plan, sección 3).
CATEGORIAS_ORDINARIAS = ("Domestic Common Stock", "Domestic Common Stock Primary Class")
BOLSAS = ("NYSE", "NASDAQ", "NYSEMKT")
# Si Sharadar marca la bolsa de las deslistadas como "DELISTED", se aceptan: la
# liquidez y el precio mínimo del universo dejan afuera a las de OTC.
BOLSAS_DESLISTADAS = ("DELISTED",)
# Acciones de `actions` que indican fusión o adquisición (deslistado sin pérdida).
ACCIONES_FUSION = ("acquisitionby", "mergerfrom")


# ----------------------------------------------------------------------------- descarga

class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401
        return None


def _pedido(url: str) -> urllib.request.Request:
    req = urllib.request.Request(url, headers={"User-Agent": "trading-research"})
    clave = os.environ.get("SHARADAR_API_KEY")
    if clave:
        req.add_header("x-api-key", clave)
    return req


def url_tabla(tabla: str, **params) -> str:
    if tabla not in TABLAS:
        raise ValueError(f"Tabla no prevista en el plan: {tabla!r}")
    q = "&".join(f"{k}={v}" for k, v in params.items())
    return f"{URL_BASE}/data/{tabla}" + (f"?{q}" if q else "")


def estado_tabla(tabla: str) -> dict:
    """Nombre, tamaño y fecha del archivo masivo (no descarga nada)."""
    with urllib.request.urlopen(_pedido(url_tabla(tabla, status="True")), timeout=60) as r:
        return json.loads(r.read().decode())


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar_tabla(tabla: str, cache: Path = CACHE_DEFECTO, refrescar: bool = False) -> Path:
    destino = cache / f"{tabla}.csv.zip"
    if destino.exists() and not refrescar:
        return destino
    cache.mkdir(parents=True, exist_ok=True)
    abridor = urllib.request.build_opener(_SinRedireccion)
    try:
        resp = abridor.open(_pedido(url_tabla(tabla, years="full")), timeout=120)
        url_final, primera = None, resp
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            raise
        url_final, primera = e.headers["Location"], None
    tmp = destino.with_suffix(".parcial")
    if primera is None:
        # URL prefirmada: sin la key.
        primera = urllib.request.urlopen(
            urllib.request.Request(url_final, headers={"User-Agent": "trading-research"}), timeout=600)
    with primera as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, length=1 << 20)
    tmp.replace(destino)
    _registrar(cache, tabla, destino)
    return destino


def _registrar(cache: Path, tabla: str, ruta: Path) -> None:
    man = cache / "manifiesto.json"
    datos = json.loads(man.read_text()) if man.exists() else {}
    datos[tabla] = {"archivo": ruta.name, "bytes": ruta.stat().st_size, "sha256": _sha256(ruta),
                    "descargado": date.today().isoformat()}
    man.write_text(json.dumps(datos, indent=2))


# ----------------------------------------------------------------------------- carga

def _leer(ruta: Path, columnas: list[str] | None = None, filtro=None,
          trozo: int = 2_000_000) -> pd.DataFrame:
    """Lee un CSV (o zip con un CSV) por partes, aplicando `filtro` a cada parte."""
    partes = []
    for df in pd.read_csv(ruta, usecols=(lambda c: c in columnas) if columnas else None,
                          chunksize=trozo, low_memory=False):
        partes.append(filtro(df) if filtro else df)
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame(columns=columnas)


def _corte(df: pd.DataFrame, col: str, desde: str | None = None) -> pd.DataFrame:
    df[col] = pd.to_datetime(df[col])
    m = df[col] <= _ultima()
    if desde is not None:
        m &= df[col] >= pd.Timestamp(desde)
    return df.loc[m]


def verificar_corte(df: pd.DataFrame, col: str) -> None:
    if len(df) and pd.to_datetime(df[col]).max() > _ultima():
        raise PermissionError(f"Hay datos posteriores a {_ultima().date()} en {col}: bloqueado (B04).")


def cargar_tickers(cache: Path = CACHE_DEFECTO) -> pd.DataFrame:
    """Tabla de tickers (instantánea actual), filas de precios de acciones (SEP)."""
    t = _leer(cache / "tickers.csv.zip")
    if "table" in t.columns:
        t = t[t["table"].isin(["SEP", "stocks"])]
    return t.drop_duplicates("ticker", keep="last").set_index("ticker")


def filtrar_ordinarias(tickers: pd.DataFrame) -> pd.DataFrame:
    cat = tickers["category"].fillna("")
    bolsa = tickers["exchange"].fillna("")
    return tickers[cat.isin(CATEGORIAS_ORDINARIAS) & bolsa.isin(BOLSAS + BOLSAS_DESLISTADAS)]


def excluir_financieras(tickers: pd.DataFrame) -> set[str]:
    """Financieras y bienes raíces (sector actual: limitación declarada en el plan)."""
    sec = tickers.get("sector", pd.Series("", index=tickers.index)).fillna("").str.lower()
    sic = tickers.get("sicsector", pd.Series("", index=tickers.index)).fillna("").str.lower()
    m = sec.str.contains("financ") | sec.str.contains("real estate") | sic.str.contains("financ")
    return set(tickers.index[m])


def cargar_precios(cache: Path, tickers: list[str], desde: str = "2000-01-01") -> pd.DataFrame:
    cols = ["ticker", "date", "close", "volume", "closeadj", "closeunadj"]
    conjunto = set(tickers)

    def filtro(df):
        df = df[df["ticker"].isin(conjunto)]
        return _corte(df, "date", desde)

    p = _leer(cache / "stocks.csv.zip", cols, filtro)
    verificar_corte(p, "date")
    return p


def paneles_precios(largo: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Paneles anchos para el motor: ajustado (dividendos + splits), bruto (sin
    ajustar), volumen tal que bruto × volumen = dólares operados, y factor de
    splits F = bruto / cierre ajustado por splits (para llevar acciones en
    circulación de una fecha a otra)."""
    largo = largo.drop_duplicates(["date", "ticker"], keep="last")
    piv = {c: largo.pivot(index="date", columns="ticker", values=c).sort_index()
           for c in ("close", "volume", "closeadj", "closeunadj")}
    cols = piv["closeadj"].columns
    piv = {k: v.reindex(columns=cols) for k, v in piv.items()}
    bruto = piv["closeunadj"].where(piv["closeunadj"] > 0)
    split = piv["close"].where(piv["close"] > 0)
    return {
        "ajustado": piv["closeadj"].where(piv["closeadj"] > 0),
        "bruto": bruto,
        "volumen": piv["volume"] * split / bruto,
        "factor_split": bruto / split,
    }


def _datekey(df: pd.DataFrame) -> pd.DataFrame:
    """La fecha de presentación se llama `datekey` (formato clásico) o `date`."""
    if "datekey" not in df.columns:
        if "date" not in df.columns:
            raise KeyError("La tabla de balances no tiene datekey ni date.")
        df = df.rename(columns={"date": "datekey"})
    return df


COLUMNAS_BALANCE = ["ticker", "dimension", "datekey", "date", "calendardate", "reportperiod",
                    "ebit", "gp", "assets", "debt", "cashneq", "sharesbas", "shareswa", "sharefactor"]


def cargar_balances(cache: Path = CACHE_DEFECTO, tickers: list[str] | None = None) -> pd.DataFrame:
    """Solo dimensiones tal-como-se-presentó (ARQ y ART), con fecha de
    presentación ≤ 31/12/2022."""
    conjunto = set(tickers) if tickers is not None else None

    def filtro(df):
        df = _datekey(df)
        df = df[df["dimension"].isin(["ARQ", "ART"])]
        if conjunto is not None:
            df = df[df["ticker"].isin(conjunto)]
        return _corte(df, "datekey")

    b = _leer(cache / "fundamentals.csv.zip", COLUMNAS_BALANCE, filtro)
    verificar_corte(b, "datekey")
    return b


def cargar_acciones(cache: Path = CACHE_DEFECTO) -> pd.DataFrame:
    a = _leer(cache / "actions.csv.zip", ["date", "action", "ticker"], lambda d: _corte(d, "date"))
    verificar_corte(a, "date")
    return a


def retorno_deslistado(acciones: pd.DataFrame, ultima_fecha: pd.Series,
                       dias: int = 31) -> pd.Series:
    """0% para los tickers con fusión o adquisición dentro de ±`dias` de su último
    precio; el resto usa el valor por defecto del panel (−30%)."""
    a = acciones[acciones["action"].str.lower().isin(ACCIONES_FUSION)]
    a = a[a["ticker"].isin(ultima_fecha.index)]
    dif = (a["date"] - a["ticker"].map(ultima_fecha)).abs()
    fusion = sorted(set(a.loc[dif <= pd.Timedelta(days=dias), "ticker"]))
    return pd.Series(0.0, index=fusion)


def cargar_daily(cache: Path, fechas: list[pd.Timestamp], tickers: list[str]) -> pd.DataFrame:
    """Tabla `daily` solo en las fechas pedidas (control cruzado, no entra en la señal)."""
    fset = set(pd.DatetimeIndex(fechas))
    conjunto = set(tickers)

    def filtro(df):
        df = df[df["ticker"].isin(conjunto)]
        df = _corte(df, "date")
        return df[df["date"].isin(fset)]

    d = _leer(cache / "daily.csv.zip", ["ticker", "date", "ev", "evebit", "marketcap"], filtro)
    verificar_corte(d, "date")
    return d


def tickers_liquidos(cache: Path, candidatos: list[str], top: int = 2000,
                     desde: str = "2000-01-01", precio_minimo: float = 5.0) -> list[str]:
    """Prefiltro para no armar paneles de 15.000 columnas: tickers que en algún mes
    estuvieron entre los `top` por volumen en dólares mediano mensual con precio
    ≥ `precio_minimo`. Es más amplio que el universo (top 1.000 de 63 sesiones)."""
    conjunto = set(candidatos)
    partes = []

    def filtro(df):
        df = df[df["ticker"].isin(conjunto)]
        df = _corte(df, "date", desde)
        df = df[df["closeunadj"] >= precio_minimo]
        df = df.assign(mes=df["date"].dt.to_period("M"), dolares=df["close"] * df["volume"])
        partes.append(df.groupby(["ticker", "mes"])["dolares"].median())
        return df.iloc[:0]

    _leer(cache / "stocks.csv.zip", ["ticker", "date", "close", "volume", "closeunadj"], filtro)
    # Un mes puede quedar partido entre dos trozos: se combina con la mediana de medianas.
    s = pd.concat(partes).groupby(level=[0, 1]).median()
    rango = s.groupby(level=1).rank(ascending=False)
    return sorted(set(rango[rango <= top].index.get_level_values(0)))


def fecha_ultimo_precio(ajustado: pd.DataFrame) -> pd.Series:
    valido = ajustado.notna().to_numpy()
    n = valido.shape[0]
    pos = np.where(valido.any(axis=0), n - 1 - np.argmax(valido[::-1], axis=0), 0)
    return pd.Series(ajustado.index[pos], index=ajustado.columns)
