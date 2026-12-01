"""Ventanas de calendario, ejecución diaria y pruebas del paso 7.

Convención de ventanas: `w[t] = 1` significa que la estrategia está invertida
durante la sesión t, es decir, gana el retorno del cierre de t−1 al cierre de t.
La compra se hace al cierre de t−1 y su costo se descuenta en t; la venta se
hace al cierre de la última sesión de la ventana y su costo se descuenta en la
sesión siguiente. Fuera de la ventana se cobra la tasa libre de riesgo.

Todas las ventanas se definen solo con el calendario de sesiones, que se conoce
de antemano salvo los cierres imprevistos (CIERRES_IMPREVISTOS), que no se usan
para anticipar vísperas de feriado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..backtest.metricas import SESIONES_ANIO, rf_diaria, sharpe
from ..datos.particiones import PRIMERA_FECHA_BLOQUEADA
from ..evaluacion.perdidas import rezago_newey_west

# Días hábiles sin sesión que no estaban programados al cierre de la sesión
# anterior. Solo afectan la definición de víspera de feriado.
CIERRES_IMPREVISTOS: frozenset[pd.Timestamp] = frozenset(pd.to_datetime([
    "1933-03-06", "1933-03-07", "1933-03-08", "1933-03-09", "1933-03-10",
    "1933-03-13", "1933-03-14",                       # feriado bancario
    "1969-02-10",                                      # nevada
    "1977-07-14",                                      # apagón de Nueva York
    "1985-09-27",                                      # huracán Gloria
    "2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14",
    "2012-10-29", "2012-10-30",                        # huracán Sandy
]))
# En 1968 la bolsa cerró los miércoles por la crisis administrativa
# (12/06/1968 a 31/12/1968): eran programados pero no son feriados.
_MIERCOLES_1968 = (pd.Timestamp("1968-06-12"), pd.Timestamp("1968-12-31"))

GASTO_SPY = 0.000945
INICIO_SPY = pd.Timestamp("1993-01-29")


def _validar_calendario(cal: pd.DatetimeIndex) -> None:
    if not cal.is_monotonic_increasing or cal.has_duplicates:
        raise ValueError("Calendario desordenado o con duplicados.")
    if len(cal) and cal[-1].date() >= PRIMERA_FECHA_BLOQUEADA:
        raise ValueError("El calendario incluye fechas bloqueadas (2023 en adelante).")


def posicion_en_mes(cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Posición de cada sesión dentro de su mes: desde el inicio (1, 2, …) y
    desde el final (−1 = última sesión del mes, −2 = anteúltima, …)."""
    _validar_calendario(cal)
    mes = pd.Series(cal.year * 100 + cal.month, index=cal)
    ini = mes.groupby(mes).cumcount() + 1
    n = mes.groupby(mes).transform("size")
    fin = ini - n - 1
    return pd.DataFrame({"inicio": ini.to_numpy(), "fin": fin.to_numpy()}, index=cal)


def ventana_c1(cal: pd.DatetimeIndex) -> pd.Series:
    """Cambio de mes: última sesión del mes y las tres primeras del siguiente."""
    p = posicion_en_mes(cal)
    w = (p["fin"] == -1) | (p["inicio"] <= 3)
    return w.astype(float).rename("C1")


def ventana_c2(cal: pd.DatetimeIndex) -> pd.Series:
    """Noviembre–abril: invertido desde el cierre de la última sesión de octubre
    hasta el cierre de la última de abril, o sea, gana las sesiones de nov–abr."""
    _validar_calendario(cal)
    w = pd.Series(np.isin(cal.month, [11, 12, 1, 2, 3, 4]), index=cal)
    return w.astype(float).rename("C2")


def vispera_feriado(cal: pd.DatetimeIndex) -> pd.Series:
    """Sesión t cuyo siguiente día hábil (lunes a viernes) no tiene sesión
    programada. Se excluyen los cierres imprevistos y los miércoles de 1968, y
    la última sesión del calendario (no se sabe qué sigue)."""
    _validar_calendario(cal)
    sesiones = set(cal)
    out = np.zeros(len(cal), dtype=bool)
    for i, t in enumerate(cal[:-1]):
        sig = t + pd.offsets.BDay(1)
        if sig in sesiones or sig in CIERRES_IMPREVISTOS:
            continue
        if _MIERCOLES_1968[0] <= sig <= _MIERCOLES_1968[1] and sig.dayofweek == 2:
            continue
        out[i] = True
    return pd.Series(out.astype(float), index=cal, name="vispera")


def ventana_c3(cal: pd.DatetimeIndex) -> pd.Series:
    """C1 más la sesión anterior a cada feriado regular."""
    w = np.maximum(ventana_c1(cal), vispera_feriado(cal))
    return w.rename("C3")


def ejecutar_ventana(r_activo: pd.Series, w: pd.Series, costo_bps: float = 10.0,
                     slippage_bps: float = 5.0, rf_anual: float = 0.03) -> pd.DataFrame:
    """Estrategia diaria: w·r + (1−w)·rf − costo·|Δw|. La posición antes de la
    primera sesión es 0 y entrar cuesta."""
    if not r_activo.index.equals(w.index):
        raise ValueError("Retornos y ventana con distinto índice.")
    if r_activo.isna().any() or w.isna().any():
        raise ValueError("Valores faltantes.")
    rf = rf_diaria(rf_anual)
    giro = w.diff().abs()
    giro.iloc[0] = abs(w.iloc[0])
    costo = giro * (costo_bps + slippage_bps) / 1e4
    r = w * r_activo + (1.0 - w) * rf - costo
    return pd.DataFrame({"w": w, "r_activo": r_activo, "giro": giro, "costo": costo,
                         "r_estrategia": r})


def _ols_hac(y: np.ndarray, x: np.ndarray) -> sm.regression.linear_model.RegressionResultsWrapper:
    lag = rezago_newey_west(len(y))
    return sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": lag})


def efecto_hac(r_activo: pd.Series, w: pd.Series, rf_anual: float = 0.03) -> dict:
    """Regresión diaria r − rf = a + b·w con varianza Newey-West."""
    y = (r_activo - rf_diaria(rf_anual)).to_numpy()
    m = _ols_hac(y, w.to_numpy(float))
    dentro = r_activo[w > 0]
    fuera = r_activo[w == 0]
    return {"b_diario": float(m.params[1]), "t_b": float(m.tvalues[1]),
            "media_dentro": float(dentro.mean()), "media_fuera": float(fuera.mean()),
            "sesiones_dentro": int(dentro.size), "sesiones_fuera": int(fuera.size)}


def alfa_diario_hac(r: pd.Series, bench: pd.Series, rf_anual: float = 0.03) -> dict:
    """Alfa de Jensen diario contra el activo, con t Newey-West."""
    rf = rf_diaria(rf_anual)
    y, x = r.align(bench, join="inner")
    m = _ols_hac((y - rf).to_numpy(), (x - rf).to_numpy())
    return {"alfa_diario": float(m.params[0]),
            "alfa_anual": float((1 + m.params[0]) ** SESIONES_ANIO - 1),
            "t_alfa": float(m.tvalues[0]), "beta": float(m.params[1]),
            "residuo": pd.Series(np.asarray(m.resid) + m.params[0], index=y.index)}


def reglas_aleatorias(cal: pd.DatetimeIndex, largo: int, extras_por_mes: pd.Series | None,
                      rng: np.random.Generator) -> pd.Series:
    """Una regla al azar: en cada mes, un bloque de `largo` sesiones seguidas
    ubicado al azar dentro del mes, más `extras_por_mes[mes]` sesiones sueltas
    al azar (para imitar las vísperas de feriado de C3)."""
    _validar_calendario(cal)
    mes = cal.year * 100 + cal.month
    w = np.zeros(len(cal))
    for m in np.unique(mes):
        idx = np.flatnonzero(mes == m)
        n = idx.size
        L = min(largo, n)
        ini = rng.integers(0, n - L + 1)
        w[idx[ini:ini + L]] = 1.0
        k = 0 if extras_por_mes is None else int(extras_por_mes.get(m, 0))
        if k:
            libres = idx[w[idx] == 0]
            w[rng.choice(libres, size=min(k, libres.size), replace=False)] = 1.0
    return pd.Series(w, index=cal)


def activo_spy_extendido(sp500tr: pd.Series, spy_ajustado: pd.Series) -> pd.Series:
    """Retornos diarios: S&P 500 con dividendos menos el gasto de SPY hasta el
    28/01/1993 y SPY ajustado desde el 01/02/1993 (su primer retorno)."""
    for s in (sp500tr, spy_ajustado):
        if s.index.max().date() >= PRIMERA_FECHA_BLOQUEADA:
            raise ValueError("Serie con fechas bloqueadas.")
    r_tr = sp500tr.pct_change().dropna() - rf_diaria(GASTO_SPY)
    r_spy = spy_ajustado.pct_change().dropna()
    r = pd.concat([r_tr[r_tr.index <= INICIO_SPY], r_spy[r_spy.index > INICIO_SPY]])
    if r.index.has_duplicates or not r.index.is_monotonic_increasing:
        raise ValueError("Empalme con fechas repetidas o desordenadas.")
    return r.rename("SPY")


def sharpe_neto(df: pd.DataFrame, rf_anual: float = 0.03) -> float:
    return sharpe(df["r_estrategia"], rf_anual)

