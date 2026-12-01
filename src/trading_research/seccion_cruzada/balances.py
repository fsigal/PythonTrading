"""Señales con datos de balances, point-in-time (paso 8, docs/plan_paso8_balances.md).

Reglas fijas del plan:
  * Solo dimensiones ARQ (saldos del último trimestre) y ART (flujos de 12 meses),
    tal como se presentaron, sin reexpresiones.
  * En la fecha de corte `d` (última sesión del mes) se usa el último balance con
    fecha de presentación `datekey` **anterior** a `d` y no más viejo que 15 meses.
  * B1 = EBIT / EV, con EV = capitalización + deuda − caja (deuda o caja faltante
    cuentan 0); EV ≤ 0 o EBIT faltante → fuera del ranking.
  * B2 = ganancia bruta / activos totales; activos ≤ 0 o faltantes → fuera.
  * B3 = promedio de los rangos percentiles de B1 y B2 dentro de los elegibles con
    ambas señales válidas.
"""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

ANTIGUEDAD_MAXIMA = pd.DateOffset(months=15)
HIPOTESIS = ("B1", "B2", "B3")


def ultimo_balance(balances: pd.DataFrame, dimension: str, corte: pd.Timestamp) -> pd.DataFrame:
    """Último registro por ticker con datekey < corte y datekey ≥ corte − 15 meses."""
    b = balances[(balances["dimension"] == dimension)
                 & (balances["datekey"] < corte)
                 & (balances["datekey"] >= corte - ANTIGUEDAD_MAXIMA)]
    orden = [c for c in ("datekey", "reportperiod") if c in b.columns]
    return b.sort_values(orden, kind="mergesort").groupby("ticker").last()


def _acciones(q: pd.DataFrame) -> pd.Series:
    s = q["sharesbas"] if "sharesbas" in q.columns else pd.Series(np.nan, index=q.index)
    if "shareswa" in q.columns:
        s = s.where(s > 0, q["shareswa"])
    if "sharefactor" in q.columns:
        s = s * q["sharefactor"].fillna(1.0)
    return s.where(s > 0)


def _valor_en(panel: pd.DataFrame, fechas: pd.Series) -> pd.Series:
    """Valor de `panel[ticker]` en la última sesión ≤ fecha (por ticker). El panel
    debe venir completado hacia adelante (ffill), que no usa datos futuros."""
    idx = panel.index
    pos = idx.searchsorted(pd.DatetimeIndex(fechas.to_numpy()), side="right") - 1
    cols = panel.columns.get_indexer(fechas.index)
    out = np.full(len(fechas), np.nan)
    ok = (pos >= 0) & (cols >= 0)
    out[ok] = panel.to_numpy()[pos[ok], cols[ok]]
    return pd.Series(out, index=fechas.index)


def capitalizacion(q: pd.DataFrame, bruto: pd.DataFrame, factor_split: pd.DataFrame,
                   hasta: int) -> pd.Series:
    """Capitalización en la fecha `hasta`.

    Sharadar expresa las acciones de la tabla de balances (sharesbas, shareswa) en la
    base de acciones de HOY: las reexpresa por todos los splits posteriores, igual que
    la columna `close` de precios. Por eso la capitalización es acciones × precio
    ajustado solo por splits en `hasta` = acciones × bruto / F(hasta), con
    F = bruto / cierre ajustado por splits. (Verificado con los datos: NVDA declara
    ~21.000 millones de acciones en 2006, la base actual tras los splits posteriores.)
    Usar la base de hoy no filtra información futura en el valor: el producto es la
    capitalización que existía en `hasta`."""
    acciones = _acciones(q)
    fila_f = factor_split.iloc[hasta].reindex(q.index)
    fila_p = bruto.iloc[hasta].reindex(q.index)
    return acciones * fila_p / fila_f


def senales_corte(balances: pd.DataFrame, bruto: pd.DataFrame, factor_split: pd.DataFrame,
                  hasta: int) -> pd.DataFrame:
    """Columnas B1 (EBIT/EV), B2 (GP/activos) y auxiliares, por ticker, con
    información disponible al cierre de la sesión `hasta`."""
    corte = bruto.index[hasta]
    q = ultimo_balance(balances, "ARQ", corte)
    t = ultimo_balance(balances, "ART", corte)
    tickers = q.index.union(t.index)
    q, t = q.reindex(tickers), t.reindex(tickers)
    mcap = capitalizacion(q.dropna(subset=["datekey"]), bruto, factor_split, hasta).reindex(tickers)
    ev = mcap + q["debt"].fillna(0.0) - q["cashneq"].fillna(0.0)
    b1 = (t["ebit"] / ev).where((ev > 0) & t["ebit"].notna())
    b2 = (t["gp"] / q["assets"]).where(q["assets"] > 0)
    return pd.DataFrame({"B1": b1, "B2": b2, "mcap": mcap, "ev": ev, "ebit": t["ebit"]})


def puntaje(senales: pd.DataFrame, hipotesis: str, univ: pd.Index) -> pd.Series:
    s = senales.reindex(univ)
    if hipotesis in ("B1", "B2"):
        return s[hipotesis].dropna()
    if hipotesis == "B3":
        ambos = s[["B1", "B2"]].dropna()
        return ambos.rank(pct=True).mean(axis=1)
    raise KeyError(hipotesis)


def armar_selector(senales_por_hasta: dict[int, pd.DataFrame], hipotesis: str,
                   excluidas: set[str], fraccion: float = 0.2,
                   registro: list | None = None) -> Callable[[int, pd.Index], pd.Index]:
    """Quintil superior del puntaje entre los elegibles no financieros."""

    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        base = pd.Index([x for x in univ if x not in excluidas])
        p = puntaje(senales_por_hasta[hasta], hipotesis, base)
        if registro is not None:
            registro.append({"hasta": hasta, "elegibles": len(base), "con_senal": len(p)})
        if p.empty:
            return pd.Index([])
        k = max(1, int(round(fraccion * len(p))))
        orden = p.sort_index().sort_values(ascending=False, kind="mergesort")
        return pd.Index(orden.index[:k])

    return seleccionar


def selector_sin_financieras(excluidas: set[str]) -> Callable[[int, pd.Index], pd.Index]:
    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        return pd.Index([x for x in univ if x not in excluidas])
    return seleccionar
