"""Paso 5: rendimiento por dividendos de 12 meses (ver docs/plan_paso5_dividendos.md).

Datos de EODHD:
  * /api/div/{CODE}.US: fecha ex (`date`), `value` (ajustado por todos los splits
    hasta hoy) y `unadjustedValue`, `currency`.
  * /api/splits/{CODE}.US: fecha y relación "nuevas/viejas".

Para no mezclar escalas se expresa todo en acciones "de hoy": el dividendo es
`value` y el precio es el cierre sin ajustar dividido por el producto de los
splits posteriores a esa fecha. Los splits posteriores (incluso después de 2022)
solo cambian la escala de numerador y denominador por igual, no aportan
información de retornos. Para cada fecha t se suman solo dividendos con fecha ex
≤ t (anunciados antes), así que no hay anticipación.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..datos.particiones import PRIMERA_FECHA_BLOQUEADA, ultima_fecha_accesible

VENTANA_DIAS = 365
ESPECIAL_MULTIPLO_MEDIANA = 2.0
ESPECIAL_VENTANA_DIAS = 730
ESPECIAL_PAGOS_PREVIOS_MIN = 2
ESPECIAL_FRACCION_PRECIO = 0.10
RENDIMIENTO_MAXIMO = 0.20


def codigo_base(columna: str) -> str:
    """'ABC#2~3' -> 'ABC' (tramos creados por la limpieza del paso 2)."""
    return columna.split("#")[0].split("~")[0]


# ---------------------------------------------------------------- descarga

def descargar_dividendos(codigos: list[str], cache: Path, hilos: int = 16,
                         por_minuto: int = 800) -> None:
    """Baja dividendos y splits de cada código a cache/div/{code}.json (reanudable)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from ..datos.universo_eodhd import _get_json

    destino = cache / "div"
    destino.mkdir(parents=True, exist_ok=True)
    hasta = ultima_fecha_accesible("validacion").isoformat()
    pendientes = [c for c in sorted(set(codigos)) if not (destino / f"{c}.json").exists()]
    lock = threading.Lock()
    intervalo = 60.0 / por_minuto
    prox = [time.monotonic()]

    def esperar() -> None:
        with lock:
            espera = prox[0] - time.monotonic()
            prox[0] = max(prox[0], time.monotonic()) + intervalo
        if espera > 0:
            time.sleep(espera)

    def tarea(c: str) -> None:
        try:
            esperar()
            div = _get_json(f"div/{c}.US", **{"from": "1999-01-01", "to": hasta})
            esperar()
            spl = _get_json(f"splits/{c}.US")
        except Exception as e:  # se registra y se sigue
            div, spl = {"error": str(e)[:80]}, []
        (destino / f"{c}.json").write_text(json.dumps({"div": div, "splits": spl}))

    with ThreadPoolExecutor(hilos) as ex:
        for i, _ in enumerate(ex.map(tarea, pendientes), 1):
            if i % 500 == 0 or i == len(pendientes):
                print(f"dividendos {i}/{len(pendientes)}", flush=True)


def cargar_dividendos(cache: Path, codigos: list[str]) -> dict[str, dict]:
    out = {}
    for c in set(codigos):
        ruta = cache / "div" / f"{c}.json"
        if ruta.exists():
            out[c] = json.loads(ruta.read_text())
    return out


# ---------------------------------------------------------------- limpieza

def tabla_dividendos(crudo: object) -> pd.DataFrame:
    """Dividendos válidos (fecha ex, monto en acciones de hoy). Descarta montos ≤ 0,
    moneda distinta de USD y fechas bloqueadas."""
    if not isinstance(crudo, list) or not crudo:
        return pd.DataFrame(columns=["ex", "valor", "sin_ajustar"])
    d = pd.DataFrame(crudo)
    if "currency" in d:
        d = d[d["currency"].fillna("USD").eq("USD")]
    d = pd.DataFrame({"ex": pd.to_datetime(d["date"], errors="coerce"),
                      "valor": pd.to_numeric(d["value"], errors="coerce"),
                      "sin_ajustar": pd.to_numeric(d.get("unadjustedValue"), errors="coerce")})
    d = d[d["ex"].notna() & (d["valor"] > 0) & (d["ex"] < pd.Timestamp(PRIMERA_FECHA_BLOQUEADA))]
    # Duplicados exactos de fecha: se conserva uno.
    return d.drop_duplicates("ex", keep="last").sort_values("ex").reset_index(drop=True)


def tabla_splits(crudo: object) -> pd.DataFrame:
    if not isinstance(crudo, list) or not crudo:
        return pd.DataFrame(columns=["fecha", "relacion"])
    filas = []
    for s in crudo:
        try:
            nuevo, viejo = (float(x) for x in str(s["split"]).split("/"))
            if nuevo > 0 and viejo > 0:
                filas.append((pd.Timestamp(s["date"]), nuevo / viejo))
        except (KeyError, ValueError):
            continue
    return pd.DataFrame(filas, columns=["fecha", "relacion"]).sort_values("fecha").reset_index(drop=True)


def factor_splits_posteriores(fechas: pd.DatetimeIndex, splits: pd.DataFrame) -> np.ndarray:
    """F(t) = producto de las relaciones de split con fecha > t."""
    if splits.empty:
        return np.ones(len(fechas))
    rel = splits["relacion"].to_numpy()
    # cola[k] = producto de rel[k:], cola[n] = 1
    cola = np.concatenate([np.cumprod(rel[::-1])[::-1], [1.0]])
    k = np.searchsorted(splits["fecha"].to_numpy(), fechas.to_numpy(), side="right")
    return cola[k]


def marcar_especiales(div: pd.DataFrame, precio_previo: np.ndarray) -> np.ndarray:
    """True si el pago es especial: > 2× la mediana de los pagos de los 24 meses
    previos (con ≥ 2 previos) o > 10% del precio (en acciones de hoy) previo a la
    fecha ex."""
    v = div["valor"].to_numpy()
    ex = div["ex"].to_numpy()
    esp = np.zeros(len(v), dtype=bool)
    for i in range(len(v)):
        ini = ex[i] - np.timedelta64(ESPECIAL_VENTANA_DIAS, "D")
        prev = v[(ex >= ini) & (ex < ex[i])]
        if len(prev) >= ESPECIAL_PAGOS_PREVIOS_MIN and v[i] > ESPECIAL_MULTIPLO_MEDIANA * np.median(prev):
            esp[i] = True
        if np.isfinite(precio_previo[i]) and v[i] > ESPECIAL_FRACCION_PRECIO * precio_previo[i]:
            esp[i] = True
    return esp


# ---------------------------------------------------------------- señal

def rendimientos(precio_bruto: pd.DataFrame, posiciones: list[int], datos: dict[str, dict],
                 excluir_especiales: bool = True) -> tuple[pd.DataFrame, dict]:
    """Rendimiento por dividendos 12 meses en cada posición (filas) y ticker (columnas).

    0 = no pagó en 12 meses (o sin datos). NaN = sin precio en esa fecha o
    rendimiento > 20% (fuera del ranking)."""
    fechas = precio_bruto.index
    fpos = fechas[posiciones]
    out = np.full((len(posiciones), precio_bruto.shape[1]), np.nan)
    stats = {"pagos": 0, "especiales": 0, "sobre_maximo": 0, "tickers_sin_datos": 0}
    ventana = np.timedelta64(VENTANA_DIAS, "D")
    for j, col in enumerate(precio_bruto.columns):
        br = precio_bruto[col]
        validos = br.notna().to_numpy()
        if not validos.any():
            continue
        crudo = datos.get(codigo_base(col))
        if crudo is None:
            stats["tickers_sin_datos"] += 1
            crudo = {}
        div = tabla_dividendos(crudo.get("div"))
        spl = tabla_splits(crudo.get("splits"))
        idx_val = np.flatnonzero(validos)
        ini, fin = fechas[idx_val[0]], fechas[idx_val[-1]]
        div = div[(div["ex"] >= ini) & (div["ex"] <= fin)].reset_index(drop=True)
        F = factor_splits_posteriores(fechas, spl)
        precio_hoy = br.to_numpy() / F  # cierre en acciones de hoy
        if len(div):
            # Precio válido de la última sesión anterior a la fecha ex.
            serie = pd.Series(precio_hoy, index=fechas).ffill()
            k = np.searchsorted(fechas.to_numpy(), div["ex"].to_numpy(), side="left") - 1
            previo = np.where(k >= 0, serie.to_numpy()[np.clip(k, 0, None)], np.nan)
            esp = marcar_especiales(div, previo)
            stats["pagos"] += len(div)
            stats["especiales"] += int(esp.sum())
            if excluir_especiales:
                div = div[~esp]
        ex = div["ex"].to_numpy()
        acum = np.concatenate([[0.0], np.cumsum(div["valor"].to_numpy())])
        t = fpos.to_numpy()
        hi = np.searchsorted(ex, t, side="right")
        lo = np.searchsorted(ex, t - ventana, side="right")
        suma = acum[hi] - acum[lo]
        p = precio_hoy[posiciones]
        y = suma / p
        sobre = y > RENDIMIENTO_MAXIMO
        stats["sobre_maximo"] += int(np.nansum(sobre))
        y = np.where(sobre, np.nan, y)
        out[:, j] = y
    return pd.DataFrame(out, index=fpos, columns=precio_bruto.columns), stats


def armar_selector(precio_index: pd.DatetimeIndex, rend: pd.DataFrame, fraccion: float,
                   registro: list | None = None):
    """Selector compatible con `backtest_mensual` (recibe la posición `hasta`)."""
    if not 0 < fraccion <= 1:
        raise ValueError("fraccion debe estar en (0, 1].")

    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        y = rend.loc[precio_index[hasta]].reindex(univ).dropna()
        if y.empty:
            return pd.Index([])
        k = max(1, int(round(fraccion * len(y))))
        orden = y.sort_index().sort_values(ascending=False, kind="mergesort")
        elegidos = orden.index[:k]
        if registro is not None:
            registro.append({"fecha": precio_index[hasta], "rankeables": len(y),
                             "pagadoras": int((y > 0).sum()), "k": k,
                             "no_pagadoras_elegidas": int((orden.iloc[:k] <= 0).sum())})
        return pd.Index(elegidos)

    return seleccionar


def dividendos_implicitos(aj: pd.DataFrame, br: pd.DataFrame) -> pd.DataFrame:
    """Rendimiento de cada dividendo implícito en el ajuste de EODHD:
    D / C_{t-1} = 1 − (aj_{t-1}/C_{t-1}) / (aj_t/C_t). Los días de split (cociente
    fuera de [0,8; 1,25]) y los valores negativos se ponen en 0. Diagnóstico."""
    q = (aj / br)
    f = q.shift(1) / q
    d = 1 - f
    d = d.where((f > 0.8) & (f < 1.25) & (d > 1e-5), 0.0)
    return d.fillna(0.0)
