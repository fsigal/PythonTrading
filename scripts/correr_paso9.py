"""Paso 9: ensamble multifactor con pesos iguales (docs/plan_paso9_ensamble.md).

Uso (claves en SHARADAR_API_KEY y EODHD_API_TOKEN, nunca en la línea):
    python scripts/correr_paso9.py --verificacion            # 2001–2022, control técnico
    python scripts/correr_paso9.py --abrir-test-bloqueado    # UNA vez, con el plan aprobado

Los datos de Sharadar se reutilizan del paso 8 (`scripts/correr_paso8.py --descargar`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from correr_paso5 import resumen_serie, spy_mensual  # noqa: E402
from correr_paso6 import sharpes_previos  # noqa: E402
from correr_paso8 import con_deslistado, por_anio, regresion_tres_factores  # noqa: E402

from trading_research.datos import particiones, sharadar
from trading_research.datos.universo_eodhd import CACHE_DEFECTO as CACHE_EODHD, _get_json
from trading_research.seccion_cruzada import Panel, alfa_hac, sharpe_deflactado
from trading_research.seccion_cruzada.backtest import (
    backtest_mensual, calcular_elegibles, fechas_rebalanceo, selector_por_senal,
)
from trading_research.seccion_cruzada.balances import selector_sin_financieras, senales_corte
from trading_research.seccion_cruzada.ensamble import FACTORES, armar_selector, tabla_factores
from trading_research.seccion_cruzada.estadistica import carteras_aleatorias
from trading_research.seccion_cruzada.senales import momentum, volatilidad_baja

RAIZ = Path(__file__).resolve().parents[1]
PLAN = RAIZ / "docs/plan_paso9_ensamble.md"
VERIFICACION = ("2001-01-01", "2022-12-31")
TEST = ("2023-01-01", "2026-11-30")
FIN_TEST = date(2026, 11, 30)
FRACCION = 0.2
N_PRUEBAS = 41
N_PRUEBAS_SENSIBILIDAD = 77
PREVIOS = Path("/mnt/project-files/resultados")
RF = 0.03


# ----------------------------------------------------------------------------- datos

def preparar_datos(cache: Path, nombre: str) -> dict:
    """Paneles de precios y balances con el corte vigente (2022 o apertura)."""
    ruta = cache / f"panel_paso9_{nombre}.pkl"
    if ruta.exists():
        return pd.read_pickle(ruta)
    tick = sharadar.cargar_tickers(cache)
    ords = sharadar.filtrar_ordinarias(tick)
    liq = sharadar.tickers_liquidos(cache, list(ords.index))
    print(f"Ordinarias: {len(ords)}; prefiltro de liquidez: {len(liq)}", flush=True)
    pan = sharadar.paneles_precios(sharadar.cargar_precios(cache, liq))
    ult = sharadar.fecha_ultimo_precio(pan["ajustado"])
    desl = sharadar.retorno_deslistado(sharadar.cargar_acciones(cache), ult)
    cols = pan["ajustado"].columns
    datos = {
        **pan,
        "factor_split": pan["factor_split"].ffill(),
        "deslistado_fusion": desl,
        "financieras": sharadar.excluir_financieras(ords.reindex(cols)),
        "balances": sharadar.cargar_balances(cache, list(cols)),
    }
    pd.to_pickle(datos, ruta)
    return datos


def preparar(datos: dict, periodo: tuple[str, str]):
    aj, br, vo, fs = (datos[k].loc[:periodo[1]] for k in ("ajustado", "bruto", "volumen", "factor_split"))
    vivos = aj.columns[aj.notna().any().to_numpy()]
    panel = Panel(aj[vivos], br[vivos], vo[vivos], retorno_deslistado=datos["deslistado_fusion"])
    fs = fs[vivos]
    reb = fechas_rebalanceo(panel.precio_ajustado.index, *periodo)
    univ = calcular_elegibles(panel, reb)
    bal = datos["balances"]
    bal = bal[bal["datekey"] <= pd.Timestamp(periodo[1])]
    factores = {a - 1: tabla_factores(senales_corte(bal, panel.precio_bruto, fs, a - 1),
                                      panel.precio_ajustado, a - 1) for a in reb}
    return panel, reb, univ, factores


def spy_test(ew, cache: Path) -> pd.Series:
    """SPY ajustado de EODHD para el test (fuera del caché cortado en 2022)."""
    destino = cache / "spy_test.csv"
    if destino.exists():
        s = pd.read_csv(destino, parse_dates=["date"])
    else:
        s = pd.DataFrame(_get_json("eod/SPY.US", **{"from": "2022-06-01", "to": FIN_TEST.isoformat()}))
        s["date"] = pd.to_datetime(s["date"])
        s.to_csv(destino, index=False)
    s = s.set_index("date")["adjusted_close"]
    p = ew.periodos
    ini = s.reindex(p.index, method="ffill").to_numpy()
    fin = s.reindex(p["fin"], method="ffill").to_numpy()
    return pd.Series(fin / ini - 1, index=p.index)


# ----------------------------------------------------------------------------- corrida

def evaluar(datos: dict, periodo, n_aleatorias: int, spy_fn, salida: Path, nombre: str) -> dict:
    panel, reb, univ, factores = preparar(datos, periodo)
    fin = datos["financieras"]
    univ_sf = {a: pd.Index([t for t in u if t not in fin]) for a, u in univ.items()}
    sel_ew = selector_sin_financieras(fin)

    ew = backtest_mensual(panel, sel_ew, reb, univ)
    spy = spy_fn(ew)
    h2 = backtest_mensual(panel, selector_por_senal(panel, volatilidad_baja, 0.1, ventana=252), reb, univ_sf)
    mom = backtest_mensual(panel, selector_por_senal(panel, momentum, 0.1, meses=12, salto=1), reb, univ_sf)

    reg: list = []
    ens = backtest_mensual(panel, armar_selector(factores, fin, FRACCION, registro=reg), reb, univ)
    f = {**ens.resumen(), **alfa_hac(ens.r_neto, ew.r_neto)}
    ex = ens.r_neto - ((1 + RF) ** (1 / 12) - 1)
    f["sharpe_mensual"] = float(ex.mean() / ex.std(ddof=1))
    f["alfa_vs_spy"] = alfa_hac(ens.r_neto, spy)
    f["tres_factores_ew_bajavol_mom"] = regresion_tres_factores(ens.r_neto, ew.r_neto, h2.r_neto, mom.r_neto)
    c = pd.DataFrame(reg)
    f["cobertura"] = {"elegibles_no_financieras_promedio": float(c["elegibles"].mean()),
                      "fraccion_con_4_factores": float((c["con_senal"] / c["elegibles"]).mean())}
    f["por_anio"] = por_anio(ens.r_neto)

    sens, sens_ew = {}, {}
    for v in (0.0, -1.0):
        pv = con_deslistado(panel, v)
        sens[str(v)] = backtest_mensual(pv, armar_selector(factores, fin, FRACCION), reb, univ).resumen()["sharpe"]
        sens_ew[str(v)] = backtest_mensual(pv, sel_ew, reb, univ).resumen()["sharpe"]
    sens["costos_x2"] = backtest_mensual(panel, armar_selector(factores, fin, FRACCION), reb, univ,
                                         costo=0.002, slippage=0.001).resumen()["sharpe"]
    sens_ew["costos_x2"] = backtest_mensual(panel, sel_ew, reb, univ, costo=0.002,
                                            slippage=0.001).resumen()["sharpe"]
    f["sensibilidad_sharpe"] = sens

    tam = dict(zip(reb, ens.periodos["n_acciones"]))
    nula = carteras_aleatorias(panel, reb, univ_sf, tam, n=n_aleatorias)
    f["aleatorias"] = {"n": n_aleatorias, "p50": float(np.median(nula)), "p95": float(np.quantile(nula, 0.95)),
                       "percentil": float((nula < f["sharpe"]).mean())}

    # Sharpe deflactado: 40 pruebas previas en acciones de EE. UU. + el ensamble.
    p6 = [json.loads((PREVIOS / f"paso6_momentum_sectorial/desarrollo_{x}.json").read_text())["hipotesis"]
          for x in ("sectores", "industrias")]
    p8 = json.loads((PREVIOS / "paso8_balances/desarrollo.json").read_text())["sharpes_mensuales_desarrollo_paso8"]
    previos = sharpes_previos() + [v["sharpe_mensual"] for d in p6 for v in d.values()] + list(p8)
    assert len(previos) == 40, len(previos)
    var = float(np.var(previos + [f["sharpe_mensual"]], ddof=1))
    f["sharpe_deflactado"] = sharpe_deflactado(ens.r_neto.to_numpy(), N_PRUEBAS, var)
    f["sharpe_deflactado_N77"] = sharpe_deflactado(ens.r_neto.to_numpy(), N_PRUEBAS_SENSIBILIDAD, var)

    ew_s, spy_s = ew.resumen()["sharpe"], resumen_serie(spy)["sharpe"]
    crit = {
        "sharpe_mayor_ew_y_spy": f["sharpe"] > ew_s and f["sharpe"] > spy_s,
        "t_alfa_vs_ew_ge_2": f["t_alfa"] >= 2,
        "supera_p95_aleatorias": f["aleatorias"]["percentil"] >= 0.95,
        "psr_deflactado_N41_ge_0_95": f["sharpe_deflactado"]["psr"] >= 0.95,
        "robusto_deslistado_y_costos": all(sens[k] > sens_ew[k] for k in sens),
    }
    crit["pasa"] = all(crit.values())
    f["criterios"] = crit

    # Diagnóstico: cada factor solo (quintil superior). No decide.
    solos = {}
    for col in FACTORES:
        r = backtest_mensual(panel, armar_selector(factores, fin, FRACCION, columnas=(col,)), reb, univ)
        solos[col] = {**r.resumen(), "t_alfa_vs_ew": alfa_hac(r.r_neto, ew.r_neto)["t_alfa"],
                      "por_anio": por_anio(r.r_neto)}

    res = {
        "periodo": periodo, "fraccion": FRACCION,
        "plan_sha256": hashlib.sha256(PLAN.read_bytes()).hexdigest(),
        "ensamble": f,
        "benchmarks": {"universo_equiponderado_sin_financieras": {**ew.resumen(), "por_anio": por_anio(ew.r_neto)},
                       "spy": {**resumen_serie(spy), "por_anio": por_anio(spy)},
                       "sharpe_ew_sensibilidad": sens_ew,
                       "baja_vol_252_decil": h2.resumen(), "momentum_12_1_decil": mom.resumen()},
        "factores_solos_diagnostico": solos,
    }
    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"{nombre}.json").write_text(json.dumps(res, indent=2, default=str))
    pd.DataFrame({"ensamble": ens.r_neto, "ew_sin_financieras": ew.r_neto, "spy": spy}).to_csv(
        salida / f"mensual_{nombre}.csv")
    print(json.dumps(res, indent=2, default=str))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=sharadar.CACHE_DEFECTO)
    ap.add_argument("--salida", type=Path, default=Path("data/resultados_paso9"))
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--verificacion", action="store_true")
    g.add_argument("--abrir-test-bloqueado", action="store_true")
    ap.add_argument("--aleatorias", type=int, default=None)
    a = ap.parse_args()
    if a.verificacion:
        datos = preparar_datos(a.cache, "hasta2022")
        evaluar(datos, VERIFICACION, a.aleatorias or 200, lambda ew: spy_mensual(CACHE_EODHD, ew),
                a.salida, "verificacion_2001_2022")
        return
    if (a.salida / "test_bloqueado.json").exists():
        raise SystemExit("El test bloqueado ya se corrió una vez: no se repite.")
    particiones.autorizar_apertura(FIN_TEST, PLAN)  # falla si el plan no está aprobado
    datos = preparar_datos(a.cache, "test")
    evaluar(datos, TEST, a.aleatorias or 1000, lambda ew: spy_test(ew, a.cache), a.salida, "test_bloqueado")


if __name__ == "__main__":
    main()
