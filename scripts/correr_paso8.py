"""Paso 8: señales con balances, datos de Sharadar (docs/plan_paso8_balances.md).

Uso (la key va en SHARADAR_API_KEY o como secreto de red, nunca en la línea):
    python scripts/correr_paso8.py --estado                # tamaño de los archivos, no descarga
    python scripts/correr_paso8.py --descargar             # las 5 tablas, historia completa
    python scripts/correr_paso8.py --calidad               # controles; si frena, se consulta
    python scripts/correr_paso8.py                         # desarrollo 2001–2015 (B1, B2, B3)
    python scripts/correr_paso8.py --validacion B3         # UNA vez, solo si pasa desarrollo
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
from correr_paso5 import resumen_serie, spy_mensual  # noqa: E402
from correr_paso6 import sharpes_previos  # noqa: E402

from trading_research.datos import sharadar
from trading_research.datos.universo_eodhd import CACHE_DEFECTO as CACHE_EODHD
from trading_research.evaluacion.perdidas import rezago_newey_west
from trading_research.seccion_cruzada import Panel, alfa_hac, sharpe_deflactado
from trading_research.seccion_cruzada.backtest import (
    PERIODOS_ANIO, backtest_mensual, calcular_elegibles, fechas_rebalanceo, selector_por_senal,
    selector_universo,
)
from trading_research.seccion_cruzada.balances import (
    HIPOTESIS, armar_selector, selector_sin_financieras, senales_corte,
)
from trading_research.seccion_cruzada.estadistica import carteras_aleatorias
from trading_research.seccion_cruzada.senales import momentum, volatilidad_baja

DESARROLLO = ("2001-01-01", "2015-12-31")
VALIDACION = ("2016-01-01", "2022-12-31")
FRACCION = 0.2
N_PRUEBAS = 40
N_PRUEBAS_SENSIBILIDAD = 76
PREVIOS = Path("/mnt/project-files/resultados")
SHARPE_EW_PASO2 = 0.25
RF = 0.03


# ----------------------------------------------------------------------------- datos

def preparar_datos(cache: Path) -> dict:
    ruta = cache / "panel_paso8.pkl"
    if ruta.exists():
        return pd.read_pickle(ruta)
    tick = sharadar.cargar_tickers(cache)
    print("Categorías × bolsa (antes de filtrar):")
    print(pd.crosstab(tick["category"].fillna("?"), tick["exchange"].fillna("?")).to_string())
    ords = sharadar.filtrar_ordinarias(tick)
    liq = sharadar.tickers_liquidos(cache, list(ords.index))
    print(f"Ordinarias: {len(ords)}; prefiltro de liquidez: {len(liq)}")
    pan = sharadar.paneles_precios(sharadar.cargar_precios(cache, liq))
    ult = sharadar.fecha_ultimo_precio(pan["ajustado"])
    desl = sharadar.retorno_deslistado(sharadar.cargar_acciones(cache), ult)
    cols = pan["ajustado"].columns
    bal = sharadar.cargar_balances(cache, list(cols))
    datos = {
        **pan,
        "factor_split": pan["factor_split"].ffill(),
        "deslistado_fusion": desl,
        "financieras": sharadar.excluir_financieras(ords.reindex(cols)),
        "deslistadas": set(ords.index[ords["isdelisted"].astype(str).str.upper().eq("Y")]) & set(cols),
        "balances": bal,
    }
    pd.to_pickle(datos, ruta)
    return datos


def armar_panel(datos: dict, hasta: str, deslistado: float = -0.30) -> tuple[Panel, pd.DataFrame]:
    aj, br, vo, fs = (datos[k].loc[:hasta] for k in ("ajustado", "bruto", "volumen", "factor_split"))
    vivos = aj.columns[aj.notna().any().to_numpy()]
    panel = Panel(aj[vivos], br[vivos], vo[vivos], retorno_deslistado=datos["deslistado_fusion"],
                  retorno_deslistado_defecto=deslistado)
    return panel, fs[vivos]


def preparar(datos: dict, periodo: tuple[str, str]):
    panel, fs = armar_panel(datos, periodo[1])
    reb = fechas_rebalanceo(panel.precio_ajustado.index, *periodo)
    univ = calcular_elegibles(panel, reb)
    bal = datos["balances"]
    bal = bal[bal["datekey"] <= pd.Timestamp(periodo[1])]
    senales = {a - 1: senales_corte(bal, panel.precio_bruto, fs, a - 1) for a in reb}
    return panel, reb, univ, senales


def con_deslistado(panel: Panel, valor: float) -> Panel:
    return Panel(panel.precio_ajustado, panel.precio_bruto, panel.volumen,
                 retorno_deslistado=panel.retorno_deslistado, retorno_deslistado_defecto=valor)


# ----------------------------------------------------------------------------- calidad

def calidad(datos: dict, cache: Path, salida: Path) -> dict:
    panel, reb, univ, senales = preparar(datos, DESARROLLO)
    fin = datos["financieras"]
    ew = backtest_mensual(panel, selector_universo, reb, univ).resumen()
    out = {"ew_todo": ew, "sharpe_ew_paso2": SHARPE_EW_PASO2,
           "dif_sharpe_vs_paso2": ew["sharpe"] - SHARPE_EW_PASO2}

    filas = []
    for a in reb:
        s = senales[a - 1]
        for t in univ[a]:
            if t in fin:
                continue
            fila = s.loc[t] if t in s.index else None
            filas.append((t in datos["deslistadas"],
                          fila is not None and np.isfinite(fila["B1"]),
                          fila is not None and np.isfinite(fila["B2"])))
    cob = pd.DataFrame(filas, columns=["deslistada", "B1", "B2"])
    g = cob.groupby("deslistada")[["B1", "B2"]].mean()
    out["cobertura"] = {("deslistadas" if k else "activas"): v.to_dict() for k, v in g.iterrows()}
    out["acciones_mes"] = cob["deslistada"].value_counts().rename({True: "deslistadas", False: "activas"}).to_dict()
    razon = (g.loc[True] / g.loc[False]) if {True, False} <= set(g.index) else pd.Series(0.0, index=["B1", "B2"])
    out["razon_cobertura_deslistadas_activas"] = razon.to_dict()

    # Control cruzado contra la tabla daily en las fechas de corte.
    idx = panel.precio_ajustado.index
    cortes = [idx[a - 1] for a in reb]
    todos = sorted(set().union(*(set(u) for u in univ.values())) - fin)
    d = sharadar.cargar_daily(cache, cortes, todos)
    rhos, rhos_mcap = [], []
    for a in reb:
        f = idx[a - 1]
        s = senales[a - 1].reindex([t for t in univ[a] if t not in fin])
        ref = d[d["date"] == f].set_index("ticker")
        propio = (s["ev"] / s["ebit"]).where((s["ev"] > 0) & (s["ebit"] > 0))
        x = pd.concat([propio.rename("p"), ref["evebit"].where(ref["evebit"] > 0).rename("r")], axis=1).dropna()
        if len(x) >= 30:
            rhos.append(x["p"].rank().corr(x["r"].rank()))
        m = pd.concat([s["mcap"].rename("p"), ref["marketcap"].rename("r")], axis=1).dropna()
        if len(m) >= 30:
            rhos_mcap.append(m["p"].rank().corr(m["r"].rank()))
    out["evebit_vs_daily_spearman_mediana"] = float(np.median(rhos)) if rhos else None
    out["mcap_vs_daily_spearman_mediana"] = float(np.median(rhos_mcap)) if rhos_mcap else None
    out["meses_comparados"] = len(rhos)

    frena = {
        "ew_difiere_de_paso2": abs(out["dif_sharpe_vs_paso2"]) > 0.05,
        "cobertura_deslistadas_baja": bool((razon < 0.8).any()),
        "evebit_no_coincide": out["evebit_vs_daily_spearman_mediana"] is None
                              or out["evebit_vs_daily_spearman_mediana"] < 0.9,
    }
    out["frena"] = frena
    out["frena_alguno"] = any(frena.values())
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "calidad.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2, default=str))
    return out


# ----------------------------------------------------------------------------- corrida

def regresion_tres_factores(r, ew, h2, mom) -> dict:
    rf = (1 + RF) ** (1 / PERIODOS_ANIO) - 1
    X = sm.add_constant(np.column_stack([ew - rf, h2 - rf, mom - rf]))
    m = sm.OLS((r - rf).to_numpy(), X).fit(cov_type="HAC",
                                           cov_kwds={"maxlags": rezago_newey_west(len(r))})
    return {"alfa_anual": float((1 + m.params[0]) ** 12 - 1), "t_alfa": float(m.tvalues[0]),
            "beta_ew": float(m.params[1]), "beta_baja_vol": float(m.params[2]),
            "beta_momentum": float(m.params[3])}


def por_anio(r: pd.Series) -> dict:
    return {str(k): float(v) for k, v in ((1 + r).groupby(r.index.year).prod() - 1).items()}


def correr(datos: dict, periodo, hipotesis: list[str], n_aleatorias: int, salida: Path,
           nombre: str) -> None:
    panel, reb, univ, senales = preparar(datos, periodo)
    fin = datos["financieras"]
    univ_sf = {a: pd.Index([t for t in u if t not in fin]) for a, u in univ.items()}
    sel_ew_sf = selector_sin_financieras(fin)

    ew_todo = backtest_mensual(panel, selector_universo, reb, univ)
    ew = backtest_mensual(panel, sel_ew_sf, reb, univ)
    h2 = backtest_mensual(panel, selector_por_senal(panel, volatilidad_baja, 0.1, ventana=252), reb, univ_sf)
    mom = backtest_mensual(panel, selector_por_senal(panel, momentum, 0.1, meses=12, salto=1), reb, univ_sf)
    spy = spy_mensual(CACHE_EODHD, ew)
    res = {"periodo": periodo, "fraccion": FRACCION,
           "benchmarks": {"universo_equiponderado_sin_financieras": ew.resumen(),
                          "universo_equiponderado_todo": ew_todo.resumen(),
                          "spy": resumen_serie(spy), "baja_vol_252_decil": h2.resumen(),
                          "momentum_12_1_decil": mom.resumen(),
                          "ew_por_anio": por_anio(ew.r_neto)},
           "hipotesis": {}}

    esc = {}
    for v in (0.0, -1.0):
        esc[v] = backtest_mensual(con_deslistado(panel, v), sel_ew_sf, reb, univ).resumen()["sharpe"]
    esc["costos_x2"] = backtest_mensual(panel, sel_ew_sf, reb, univ, costo=0.002,
                                        slippage=0.001).resumen()["sharpe"]
    res["benchmarks"]["sharpe_ew_sensibilidad"] = {str(k): s for k, s in esc.items()}

    for h in hipotesis:
        reg: list = []
        r = backtest_mensual(panel, armar_selector(senales, h, fin, FRACCION, reg), reb, univ)
        fila = {**r.resumen(), **alfa_hac(r.r_neto, ew.r_neto)}
        ex = r.r_neto - ((1 + RF) ** (1 / 12) - 1)
        fila["sharpe_mensual"] = float(ex.mean() / ex.std(ddof=1))
        fila["alfa_vs_spy"] = alfa_hac(r.r_neto, spy)
        fila["tres_factores_ew_bajavol_mom"] = regresion_tres_factores(r.r_neto, ew.r_neto, h2.r_neto, mom.r_neto)
        c = pd.DataFrame(reg)
        fila["cobertura"] = {"elegibles_promedio": float(c["elegibles"].mean()),
                             "fraccion_con_senal": float((c["con_senal"] / c["elegibles"]).mean())}
        fila["por_anio"] = por_anio(r.r_neto)
        crisis = r.r_neto[(r.r_neto.index >= "2007-01-01") & (r.r_neto.index <= "2009-12-31")]
        if len(crisis):
            fila["retorno_2007_2009"] = float((1 + crisis).prod() - 1)
        sens = {}
        for v in (0.0, -1.0):
            sens[str(v)] = backtest_mensual(con_deslistado(panel, v), armar_selector(senales, h, fin, FRACCION),
                                            reb, univ).resumen()["sharpe"]
        sens["costos_x2"] = backtest_mensual(panel, armar_selector(senales, h, fin, FRACCION), reb, univ,
                                             costo=0.002, slippage=0.001).resumen()["sharpe"]
        fila["sensibilidad_sharpe"] = sens
        if n_aleatorias:
            tam = dict(zip(reb, r.periodos["n_acciones"]))
            nula = carteras_aleatorias(panel, reb, univ_sf, tam, n=n_aleatorias)
            fila["aleatorias"] = {"n": n_aleatorias, "p50": float(np.median(nula)),
                                  "p95": float(np.quantile(nula, 0.95)),
                                  "percentil": float((nula < fila["sharpe"]).mean())}
        fila["_r"] = r.r_neto
        res["hipotesis"][h] = fila

    # Sharpe deflactado: 37 pruebas previas (pasos 2, 5 y 6) + B1, B2, B3.
    p6 = [json.loads((PREVIOS / f"paso6_momentum_sectorial/desarrollo_{x}.json").read_text())["hipotesis"]
          for x in ("sectores", "industrias")]
    previos = sharpes_previos() + [v["sharpe_mensual"] for d in p6 for v in d.values()]
    assert len(previos) == 37, len(previos)
    if nombre == "desarrollo":
        propios = [f["sharpe_mensual"] for f in res["hipotesis"].values()]
        res["sharpes_mensuales_desarrollo_paso8"] = propios
    else:
        propios = json.loads((salida / "desarrollo.json").read_text())["sharpes_mensuales_desarrollo_paso8"]
    var = float(np.var(previos + propios, ddof=1))
    ew_s = ew.resumen()["sharpe"]
    sens_ew = res["benchmarks"]["sharpe_ew_sensibilidad"]
    for h, f in res["hipotesis"].items():
        r = f.pop("_r").to_numpy()
        f["sharpe_deflactado"] = sharpe_deflactado(r, N_PRUEBAS, var)
        f["sharpe_deflactado_N76"] = sharpe_deflactado(r, N_PRUEBAS_SENSIBILIDAD, var)
        crit = {
            "sharpe_mayor_ew_y_t_ge_2": f["sharpe"] > ew_s and f["t_alfa"] >= 2,
            "supera_p95_aleatorias": f.get("aleatorias", {}).get("percentil", 0) >= 0.95,
            "robusto_deslistado_y_costos": all(f["sensibilidad_sharpe"][k] > sens_ew[k]
                                               for k in ("0.0", "-1.0", "costos_x2")),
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
    ap.add_argument("--cache", type=Path, default=sharadar.CACHE_DEFECTO)
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--descargar", action="store_true")
    ap.add_argument("--calidad", action="store_true")
    ap.add_argument("--validacion", choices=HIPOTESIS)
    ap.add_argument("--aleatorias", type=int, default=None)
    ap.add_argument("--salida", type=Path, default=Path("data/resultados_paso8"))
    a = ap.parse_args()
    if a.estado:
        for t in sharadar.TABLAS:
            print(t, sharadar.estado_tabla(t))
        return
    if a.descargar:
        for t in sharadar.TABLAS:
            print("Descargando", t, "→", sharadar.descargar_tabla(t, a.cache))
        return
    datos = preparar_datos(a.cache)
    if a.calidad:
        calidad(datos, a.cache, a.salida)
        return
    if a.validacion is None:
        correr(datos, DESARROLLO, list(HIPOTESIS), 200 if a.aleatorias is None else a.aleatorias,
               a.salida, "desarrollo")
    else:
        if (a.salida / "validacion.json").exists():
            raise SystemExit("La validación ya se corrió una vez: no se repite.")
        correr(datos, VALIDACION, [a.validacion], 1000 if a.aleatorias is None else a.aleatorias,
               a.salida, "validacion")


if __name__ == "__main__":
    main()
