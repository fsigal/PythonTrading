"""Limpieza del panel de EODHD antes de construir el universo.

Problemas observados en la descarga del 30/11/2026 (ver docs/decisiones.md):
  1. Sesiones espurias (feriados) con 1–4 tickers.
  2. Impresiones erróneas: el precio salta ×N y vuelve al día siguiente.
  3. Tickers reutilizados: un código "_old" mezcla la historia de dos empresas
     separadas por un hueco largo sin cotización.
  4. Series basura de ADR / F-shares que hoy cotizan en OTC.

Reglas (todas fijas y documentadas, no ajustadas a resultados):
  * Sesión válida si cotizan ≥ 20% de la mediana móvil de tickers.
  * Pico revertido: |log r_t| > log 2 y |log r_t + log r_{t+1}| < 0,2 → NaN.
  * Hueco > 60 sesiones: la serie se parte en tickers distintos (CODE#2, ...).
    El tramo anterior al hueco se trata como deslistado.
  * Se excluyen los tickers que hoy cotizan activos en PINK/OTC.
  * Se excluyen warrants, units y derechos mal tipificados (-WS, -WT, -U, -UN, -R, -RT).
  * Corte de nivel (error de ajuste, ver `cortes_de_nivel`): la serie se parte
    y el tramo previo NO se trata como deslistado (retorno de deslistado 0).
  * Serie errática: ≥ 2 días con |log r| > log 3 partiendo de un precio ≥ US$ 5
    → se excluye el ticker. Un solo evento se conserva (puede ser una quiebra real).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

UMBRAL_SESION = 0.2
HUECO_MAXIMO = 60
BOLSAS_OTC = ("PINK", "OTC")  # prefijo
PATRON_NO_ACCION = r"-(?:WS|WT|U|UN|R|RT)(?:-|$)"
EVENTOS_ERRATICOS_MAX = 1


def sesiones_validas(precio: pd.DataFrame) -> pd.Series:
    n = precio.notna().sum(axis=1)
    return n >= UMBRAL_SESION * n.rolling(63, center=True, min_periods=1).median()


def quitar_picos(precio: pd.DataFrame, iteraciones: int = 3) -> tuple[pd.DataFrame, int]:
    """Pone NaN en los precios de picos que se revierten al día siguiente.
    Devuelve el panel limpio y la cantidad de puntos eliminados."""
    p = precio.copy()
    total = 0
    for _ in range(iteraciones):
        lp = np.log(p.ffill(limit=5))
        lr = lp.diff()
        sig = lr.shift(-1)
        sig2 = lr.shift(-2)
        pico = (lr.abs() > np.log(2)) & ((lr + sig).abs() < 0.2) & p.notna()
        # Pico de dos días: sube (o baja) y vuelve al nivel previo en t+2.
        pico2 = ((lr.abs() > np.log(2)) & ((lr + sig + sig2).abs() < 0.2)
                 & (sig.abs() < np.log(2)) & p.notna())
        pico = pico | pico2 | (pico2.shift(1, fill_value=False) & p.notna())
        k = int(pico.to_numpy().sum())
        if k == 0:
            break
        total += k
        p = p.mask(pico)
    return p, total


def partir_por_huecos(*paneles: pd.DataFrame, hueco: int = HUECO_MAXIMO) -> tuple[pd.DataFrame, ...]:
    """Parte cada ticker en tramos separados por más de `hueco` sesiones sin precio.
    Se aplica la misma partición (definida por el primer panel) a todos."""
    base = paneles[0]
    v = base.notna().to_numpy()
    nuevos = [dict() for _ in paneles]
    for j, c in enumerate(base.columns):
        pos = np.flatnonzero(v[:, j])
        if pos.size == 0:
            continue
        cortes = np.flatnonzero(np.diff(pos) > hueco)
        limites = np.split(pos, cortes + 1)
        for k, tramo in enumerate(limites):
            nombre = c if k == 0 else f"{c}#{k + 1}"
            for d, pn in zip(nuevos, paneles):
                col = pd.Series(np.nan, index=base.index)
                col.iloc[tramo[0] : tramo[-1] + 1] = pn.iloc[tramo[0] : tramo[-1] + 1, j]
                d[nombre] = col
    return tuple(pd.DataFrame(d) for d in nuevos)


def cortes_de_nivel(aj: pd.DataFrame, br: pd.DataFrame) -> pd.DataFrame:
    """Días con salto |log r| > log 3 que parecen error de ajuste y no un evento real:
    el ajustado y el bruto no saltan igual (factor de ajuste roto), o el salto es
    hacia arriba (un ×3 real en un día es rarísimo; los errores, frecuentes).
    Las caídas que el precio bruto confirma se conservan: pueden ser quiebras."""
    la = np.log(aj).diff()
    lb = np.log(br).diff()
    grande = la.abs() > np.log(3)
    corte = grande & (((la - lb).abs() > np.log(1.5)) | (la > 0))
    # Caída > 90% en un día seguida de más de 63 sesiones de cotización: no es una
    # quiebra (que deslista o se hunde en semanas) sino un factor de ajuste roto.
    restantes = aj.notna()[::-1].cumsum()[::-1]
    corte |= (la < -np.log(10)) & (restantes > 63)
    return corte


def partir_en(aj: pd.DataFrame, br: pd.DataFrame, vo: pd.DataFrame, cortes: pd.DataFrame):
    """Parte cada ticker en los días marcados. Devuelve paneles y los nombres de
    los tramos que terminan por un corte de datos (no son deslistados)."""
    cols_corte = cortes.columns[cortes.any().to_numpy()]
    if len(cols_corte) == 0:
        return aj, br, vo, []
    nuevos = [{}, {}, {}]
    sin_deslistado = []
    for c in cols_corte:
        dias = np.flatnonzero(cortes[c].to_numpy())
        bordes = [0, *dias, len(aj)]
        for k, (i0, i1) in enumerate(zip(bordes[:-1], bordes[1:])):
            nombre = c if k == 0 else f"{c}~{k + 1}"
            for d, pn in zip(nuevos, (aj, br, vo)):
                col = pd.Series(np.nan, index=aj.index)
                col.iloc[i0:i1] = pn[c].iloc[i0:i1]
                d[nombre] = col
            if i1 < len(aj):
                sin_deslistado.append(nombre)
    resto = [df.drop(columns=cols_corte) for df in (aj, br, vo)]
    aj, br, vo = (pd.concat([r, pd.DataFrame(d)], axis=1) for r, d in zip(resto, nuevos))
    return aj, br, vo, sin_deslistado


def excluir_otc_activos(simbolos: pd.DataFrame) -> set[str]:
    m = simbolos["Exchange"].astype(str).str.startswith(BOLSAS_OTC) & ~simbolos["deslistado"].astype(bool)
    return set(simbolos.loc[m, "Code"])


def limpiar(aj: pd.DataFrame, br: pd.DataFrame, vo: pd.DataFrame,
            simbolos: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    info: dict = {}
    ok = sesiones_validas(aj)
    info["sesiones_espurias"] = int((~ok).sum())
    aj, br, vo = aj[ok], br[ok], vo[ok]
    if simbolos is not None:
        fuera = excluir_otc_activos(simbolos) & set(aj.columns)
        info["otc_activos_excluidos"] = len(fuera)
        aj, br, vo = (df.drop(columns=sorted(fuera)) for df in (aj, br, vo))
    aj2, info["picos_eliminados"] = quitar_picos(aj)
    br, vo = br.where(aj2.notna()), vo.where(aj2.notna())
    antes = aj2.shape[1]
    # Partir solo los tickers con huecos largos (más barato que recorrer todos).
    v = aj2.notna().to_numpy()
    con_hueco = []
    for j in range(v.shape[1]):
        pos = np.flatnonzero(v[:, j])
        if pos.size and np.any(np.diff(pos) > HUECO_MAXIMO):
            con_hueco.append(aj2.columns[j])
    if con_hueco:
        partes = partir_por_huecos(aj2[con_hueco], br[con_hueco], vo[con_hueco])
        resto = [df.drop(columns=con_hueco) for df in (aj2, br, vo)]
        aj2, br, vo = (pd.concat([r, p], axis=1) for r, p in zip(resto, partes))
    info["tickers_partidos"] = len(con_hueco)
    base = pd.Index([c.split("#")[0] for c in aj2.columns])
    no_accion = base.str.contains(PATRON_NO_ACCION, regex=True)
    lr = np.log(aj2).diff()
    eventos = ((lr.abs() > np.log(3)) & (br.shift(1) >= 5)).sum()
    erratico = (eventos > EVENTOS_ERRATICOS_MAX).to_numpy()
    info["no_acciones_excluidas"] = int(no_accion.sum())
    info["erraticos_excluidos"] = int((erratico & ~no_accion).sum())
    keep = aj2.columns[~(no_accion | erratico)]
    aj2, br, vo = aj2[keep], br[keep], vo[keep]
    aj2, br, vo, sin_desl = partir_en(aj2, br, vo, cortes_de_nivel(aj2, br))
    info["cortes_de_nivel"] = len(sin_desl)
    info["sin_deslistado"] = sin_desl
    info["tickers_nuevos_por_particion"] = aj2.shape[1] - antes
    return aj2, br, vo, info
