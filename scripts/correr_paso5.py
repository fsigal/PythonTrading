"""Paso 5: señal de rendimiento por dividendos (docs/plan_paso5_dividendos.md).

Uso:
    python scripts/correr_paso2.py --descargar                 # precios (paso 2)
    EODHD_API_TOKEN=... python scripts/correr_paso5.py --descargar
    python scripts/correr_paso5.py --calidad                   # control de cobertura
    python scripts/correr_paso5.py                             # desarrollo 2001–2015
    python scripts/correr_paso5.py --validacion D1             # UNA vez, si pasa desarrollo
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from correr_paso2 import DESARROLLO, VALIDACION, cargar_panel  # noqa: E402

from trading_research.datos.universo_eodhd import CACHE_DEFECTO, descargar_precios, lista_simbolos
from trading_research.evaluacion.perdidas import rezago_newey_west
from trading_research.seccion_cruzada import Panel, alfa_hac, sharpe_deflactado
from trading_research.seccion_cruzada.backtest import (
    PERIODOS_ANIO, backtest_mensual, calcular_elegibles, fechas_rebalanceo, selector_por_senal,
    selector_universo,
)
from trading_research.seccion_cruzada.dividendos import (
    armar_selector, cargar_dividendos, codigo_base, descargar_dividendos, dividendos_implicitos,
    rendimientos,
)
from trading_research.seccion_cruzada.estadistica import carteras_aleatorias
from trading_research.seccion_cruzada.senales import volatilidad_baja

VARIANTES = {"D1": 0.1, "D2": 0.2}
RUTA_PASO2 = Path("/mnt/project-files/resultados/paso2_desarrollo_2001_2015/desarrollo.json")
N_PRUEBAS = 34
N_PRUEBAS_SENSIBILIDAD = 41
RF = 0.03


def preparar(cache: Path, periodo: tuple[str, str]):
    panel = cargar_panel(cache, periodo[1])
    reb = fechas_rebalanceo(panel.precio_ajustado.index, *periodo)
    univ = calcular_elegibles(panel, reb)
    return panel, reb, univ


def tickers_universo(univ: dict) -> list[str]:
    return sorted(set().union(*(set(u) for u in univ.values())))


def con_deslistado(panel: Panel, valor: float) -> Panel:
    return Panel(panel.precio_ajustado, panel.precio_bruto, panel.volumen,
                 retorno_deslistado=panel.retorno_deslistado, retorno_deslistado_defecto=valor)


def spy_mensual(cache: Path, ew) -> pd.Series:
    spy = descargar_precios("SPY", cache).set_index("date")["adjusted_close"]
    p = ew.periodos
    ini = spy.reindex(p.index, method="ffill").to_numpy()
    fin = spy.reindex(p["fin"], method="ffill").to_numpy()
    return pd.Series(fin / ini - 1, index=p.index)


def resumen_serie(r: pd.Series) -> dict:
    x = r.to_numpy()
    rf = (1 + RF) ** (1 / PERIODOS_ANIO) - 1
    v = np.cumprod(1 + x)
    pico = np.maximum.accumulate(np.concatenate([[1.0], v]))[1:]
    return {"cagr": float(v[-1] ** (PERIODOS_ANIO / len(x)) - 1),
            "volatilidad": float(x.std(ddof=1) * np.sqrt(PERIODOS_ANIO)),
            "sharpe": float((x - rf).mean() / (x - rf).std(ddof=1) * np.sqrt(PERIODOS_ANIO)),
            "drawdown_maximo": float((v / pico - 1).min())}


def regresion_dos_factores(r: pd.Series, ew: pd.Series, h2: pd.Series) -> dict:
    rf = (1 + RF) ** (1 / PERIODOS_ANIO) - 1
    X = sm.add_constant(np.column_stack([ew - rf, h2 - rf]))
    m = sm.OLS((r - rf).to_numpy(), X).fit(cov_type="HAC",
                                           cov_kwds={"maxlags": rezago_newey_west(len(r))})
    return {"alfa_anual": float((1 + m.params[0]) ** 12 - 1), "t_alfa": float(m.tvalues[0]),
            "beta_ew": float(m.params[1]), "beta_baja_vol": float(m.params[2]),
            "t_beta_baja_vol": float(m.tvalues[2])}


def calidad(cache: Path, salida: Path) -> dict:
    """Cobertura de la API contra los dividendos implícitos en adjusted_close,
    en los meses en que cada acción está en el universo (2001–2015)."""
    panel, reb, univ = preparar(cache, DESARROLLO)
    datos = cargar_dividendos(cache, [codigo_base(c) for c in tickers_universo(univ)])
    pos = [a - 1 for a in reb]
    api, _ = rendimientos(panel.precio_bruto, pos, datos, excluir_especiales=False)
    imp_d = dividendos_implicitos(panel.precio_ajustado, panel.precio_bruto)
    imp = imp_d.rolling(252, min_periods=1).sum().iloc[pos]
    simb = lista_simbolos(cache)
    deslistado = set(simb.loc[simb["deslistado"].astype(bool), "Code"])
    filas = []
    for a in reb:
        d = panel.precio_ajustado.index[a - 1]
        for t in univ[a]:
            filas.append((t, codigo_base(t) in deslistado, imp.at[d, t], api.at[d, t]))
    df = pd.DataFrame(filas, columns=["ticker", "deslistada", "implicito", "api"])
    df["api"] = df["api"].fillna(0.2)  # >20%: cuenta como cubierto
    out = {}
    for k, g in df.groupby("deslistada"):
        # Fracción de los dividendos implícitos que la API captura.
        cob = float(np.minimum(g["api"], g["implicito"]).sum() / g["implicito"].sum())
        out["deslistadas" if k else "activas"] = {
            "acciones_mes": int(len(g)),
            "cobertura_api_vs_implicito": cob,
            "pagan_segun_implicito": float((g["implicito"] > 0.005).mean()),
            "pagan_segun_api": float((g["api"] > 0).mean()),
            "faltan_en_api": float(((g["implicito"] > 0.01) & (g["api"] == 0)).mean()),
        }
    out["razon_deslistadas_activas"] = (out["deslistadas"]["cobertura_api_vs_implicito"]
                                        / out["activas"]["cobertura_api_vs_implicito"])
    out["frena"] = out["razon_deslistadas_activas"] < 0.8
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "calidad.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return out


def correr(cache: Path, periodo, variantes: list[str], n_aleatorias: int, salida: Path,
           nombre: str) -> None:
    panel, reb, univ = preparar(cache, periodo)
    datos = cargar_dividendos(cache, [codigo_base(c) for c in tickers_universo(univ)])
    pos = [a - 1 for a in reb]
    rend, stats = rendimientos(panel.precio_bruto, pos, datos)
    rend_sin_filtro, _ = rendimientos(panel.precio_bruto, pos, datos, excluir_especiales=False)
    idx = panel.precio_ajustado.index

    ew = backtest_mensual(panel, selector_universo, reb, univ)
    h2 = backtest_mensual(panel, selector_por_senal(panel, volatilidad_baja, 0.1, ventana=252), reb, univ)
    spy = spy_mensual(cache, ew)
    res = {"periodo": periodo, "datos": stats,
           "benchmarks": {"universo_equiponderado": ew.resumen(), "spy": resumen_serie(spy),
                          "baja_vol_252_decil": h2.resumen()},
           "variantes": {}}

    escenarios = {}
    for v in (-0.30, 0.0, -1.0):
        pv = con_deslistado(panel, v)
        escenarios[v] = backtest_mensual(pv, selector_universo, reb, univ).resumen()["sharpe"]
    res["benchmarks"]["sharpe_ew_por_deslistado"] = {str(k): s for k, s in escenarios.items()}

    for nombre_v in variantes:
        f = VARIANTES[nombre_v]
        reg: list = []
        r = backtest_mensual(panel, armar_selector(idx, rend, f, reg), reb, univ)
        fila = {"fraccion": f, **r.resumen(), **alfa_hac(r.r_neto, ew.r_neto)}
        fila["alfa_vs_spy"] = alfa_hac(r.r_neto, spy)
        fila["dos_factores_ew_bajavol"] = regresion_dos_factores(r.r_neto, ew.r_neto, h2.r_neto)
        cob = pd.DataFrame(reg)
        fila["cobertura"] = {"pagadoras_promedio": float(cob["pagadoras"].mean()),
                             "fraccion_pagadoras": float((cob["pagadoras"] / cob["rankeables"]).mean()),
                             "meses_con_no_pagadoras": int((cob["no_pagadoras_elegidas"] > 0).sum())}
        # Solapamiento con el decil de baja volatilidad.
        sel_h2 = selector_por_senal(panel, volatilidad_baja, 0.1, ventana=252)
        sel_d = armar_selector(idx, rend, f)
        sol = [len(set(sel_d(a - 1, univ[a])) & set(sel_h2(a - 1, univ[a]))) / max(1, len(sel_d(a - 1, univ[a])))
               for a in reb]
        fila["solapamiento_con_baja_vol"] = float(np.mean(sol))
        # Sensibilidades.
        sens = {}
        for v in (0.0, -1.0):
            pv = con_deslistado(panel, v)
            sens[f"deslistado_{v:+.0%}"] = backtest_mensual(pv, armar_selector(idx, rend, f), reb, univ).resumen()["sharpe"]
        sens["costos_x2"] = backtest_mensual(panel, armar_selector(idx, rend, f), reb, univ,
                                             costo=0.002, slippage=0.001).resumen()["sharpe"]
        sens["sin_filtro_especiales"] = backtest_mensual(
            panel, armar_selector(idx, rend_sin_filtro, f), reb, univ).resumen()["sharpe"]
        fila["sensibilidad_sharpe"] = sens
        if n_aleatorias:
            tam = dict(zip(reb, r.periodos["n_acciones"]))
            nula = carteras_aleatorias(panel, reb, univ, tam, n=n_aleatorias)
            fila["aleatorias"] = {"n": n_aleatorias, "p50": float(np.median(nula)),
                                  "p95": float(np.quantile(nula, 0.95)),
                                  "percentil": float((nula < fila["sharpe"]).mean())}
        fila["_r"] = r.r_neto
        res["variantes"][nombre_v] = fila

    # Sharpe deflactado: N = 32 del paso 2 + 2 del paso 5, varianza con los Sharpes
    # mensuales de desarrollo (el paso 2 los publica anualizados).
    previos = [x["sharpe"] / np.sqrt(12) for x in json.loads(RUTA_PASO2.read_text())
               if x["hipotesis"] != "universo_equiponderado"]
    assert len(previos) == 32, len(previos)
    rf = (1 + RF) ** (1 / 12) - 1
    if nombre == "desarrollo":
        propios = [float((f["_r"] - rf).mean() / (f["_r"] - rf).std(ddof=1)) for f in res["variantes"].values()]
        res["sharpes_mensuales_desarrollo_paso5"] = propios
    else:
        propios = json.loads((salida / "desarrollo.json").read_text())["sharpes_mensuales_desarrollo_paso5"]
    var = float(np.var(previos + propios, ddof=1))
    for nombre_v, f in res["variantes"].items():
        r = f.pop("_r").to_numpy()
        f["sharpe_deflactado"] = sharpe_deflactado(r, N_PRUEBAS, var)
        f["sharpe_deflactado_N41"] = sharpe_deflactado(r, N_PRUEBAS_SENSIBILIDAD, var)
        ew_s = res["benchmarks"]["sharpe_ew_por_deslistado"]
        crit = {
            "sharpe_mayor_ew_y_t_ge_2": f["sharpe"] > ew.resumen()["sharpe"] and f["t_alfa"] >= 2,
            "supera_p95_aleatorias": f.get("aleatorias", {}).get("percentil", 0) >= 0.95,
            "robusto_deslistado": all(f["sensibilidad_sharpe"][f"deslistado_{v:+.0%}"] > ew_s[str(v)]
                                      for v in (0.0, -1.0)),
        }
        if nombre == "validacion":
            crit["psr_deflactado_ge_0_95"] = f["sharpe_deflactado"]["psr"] >= 0.95
        crit["pasa"] = all(crit.values())
        f["criterios"] = crit
    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"{nombre}.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=2, default=str))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=CACHE_DEFECTO)
    ap.add_argument("--descargar", action="store_true")
    ap.add_argument("--calidad", action="store_true")
    ap.add_argument("--validacion", choices=sorted(VARIANTES))
    ap.add_argument("--aleatorias", type=int, default=None)
    ap.add_argument("--salida", type=Path, default=Path("data/resultados_paso5"))
    a = ap.parse_args()
    if a.descargar:
        _, _, univ = preparar(a.cache, ("2001-01-01", VALIDACION[1]))
        descargar_dividendos([codigo_base(c) for c in tickers_universo(univ)], a.cache)
        descargar_precios("SPY", a.cache)
        return
    if a.calidad:
        calidad(a.cache, a.salida)
        return
    if a.validacion is None:
        correr(a.cache, DESARROLLO, list(VARIANTES), 200 if a.aleatorias is None else a.aleatorias,
               a.salida, "desarrollo")
    else:
        if (a.salida / "validacion.json").exists():
            raise SystemExit("La validación ya se corrió una vez: no se repite.")
        correr(a.cache, VALIDACION, [a.validacion], 1000 if a.aleatorias is None else a.aleatorias,
               a.salida, "validacion")


if __name__ == "__main__":
    main()
