"""Paso 6: momentum por sector e industria (docs/plan_paso6_momentum_sectorial.md).

Uso:
    python scripts/correr_paso6.py sectores DIR_CSV SALIDA                 # desarrollo A
    python scripts/correr_paso6.py sectores DIR_CSV SALIDA --validar S1    # una sola vez
    python scripts/correr_paso6.py industrias SALIDA [--cache data/eodhd] [--sectores DIR_CSV]
    python scripts/correr_paso6.py industrias SALIDA --validar             # una sola vez

En desarrollo nunca se calculan retornos posteriores al fin del desarrollo. Nada
se lee desde 2023. Las métricas que deciden se calculan con retornos mensuales.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

from trading_research.evaluacion.perdidas import rezago_newey_west
from trading_research.rotacion import ejecutar_pesos, precios_fin_de_mes
from trading_research.seccion_cruzada import alfa_hac, sharpe_deflactado
from trading_research.sectores import (SECTORES, cargar_sectores, diferir_una_sesion,
                                       pesos_aleatorios, pesos_igual_peso,
                                       pesos_momentum_sectorial)

COSTO, SLIP = 10.0, 5.0
RF = 0.03
A_TRAMOS = {"desarrollo": ("1988-05-01", "2005-12-31"),
            "validacion": ("2006-01-01", "2022-12-31")}
B_TRAMOS = {"desarrollo": ("2001-01-01", "2015-12-31"),
            "validacion": ("2016-01-01", "2022-12-31")}
A_HIPOTESIS = {"S1": dict(meses=12, salto=1), "S2": dict(meses=6, salto=0)}
N_PRUEBAS = 37
PREVIOS = Path("/mnt/project-files/resultados")


def sharpes_previos() -> list[float]:
    """Sharpes mensuales de las 34 pruebas previas en acciones de EE. UU. (pasos 2 y 5)."""
    p2 = json.loads((PREVIOS / "paso2_desarrollo_2001_2015/desarrollo.json").read_text())
    p5 = json.loads((PREVIOS / "paso5_dividendos/desarrollo.json").read_text())
    srs = [f["sharpe_mensual"] for f in p2 if "sharpe_mensual" in f]
    v5 = p5["sharpes_mensuales_desarrollo_paso5"]
    srs += list(v5.values()) if isinstance(v5, dict) else list(v5)
    assert len(srs) == 34, len(srs)
    return [float(x) for x in srs]


def mensual(r_diario: pd.Series) -> pd.Series:
    m = (1 + r_diario).groupby(r_diario.index.to_period("M")).prod() - 1
    m.index = m.index.to_timestamp("M")
    return m


def resumen_mensual(r: pd.Series) -> dict:
    rf = (1 + RF) ** (1 / 12) - 1
    v = (1 + r).cumprod()
    ex = r - rf
    return {"desde": str(r.index[0].date()), "hasta": str(r.index[-1].date()), "meses": len(r),
            "cagr": float(v.iloc[-1] ** (12 / len(r)) - 1),
            "volatilidad": float(r.std(ddof=1) * np.sqrt(12)),
            "sharpe": float(ex.mean() / ex.std(ddof=1) * np.sqrt(12)),
            "sharpe_mensual": float(ex.mean() / ex.std(ddof=1)),
            "drawdown_maximo": float((v / v.cummax().clip(lower=1.0) - 1).min())}


# ----------------------------------------------------------------------------- A

def _correr_a(px, pesos: pd.DataFrame, tramo: tuple[str, str], costo_mult: float = 1.0):
    w = diferir_una_sesion(pesos.dropna(), px.index)
    w = w.loc[: tramo[1]]
    df = ejecutar_pesos(px, w, COSTO * costo_mult, SLIP * costo_mult, fin=tramo[1])
    df = df.loc[tramo[0]:]
    return mensual(df["r_estrategia"]), df


def _metricas_a(r: pd.Series, df: pd.DataFrame, ew: pd.Series, w: pd.DataFrame) -> dict:
    out = resumen_mensual(r)
    out.update(alfa_hac(r, ew, RF))
    out["turnover_anual"] = float(df["turnover"].sum() * 12 / len(r))
    out["costo_anual"] = float(df["costo"].sum() * 12 / len(r))
    wt = w.dropna().loc[r.index[0] - pd.offsets.MonthEnd(1): r.index[-1]]
    out["peso_medio"] = {k: round(float(v), 4) for k, v in wt.mean().items() if v > 0}
    return out


def _aleatorias_a(px, pm, tramo, n, semilla=12345, sectores=list(SECTORES)) -> np.ndarray:
    rng = np.random.default_rng(semilla)
    out = np.empty(n)
    for k in range(n):
        r, _ = _correr_a(px, pesos_aleatorios(pm, rng, sectores=sectores), tramo)
        out[k] = resumen_mensual(r)["sharpe"]
    return out


def sectores(dir_csv: str, salida: Path, validar: str | None) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    px = cargar_sectores(dir_csv)
    pm = precios_fin_de_mes(px)
    tramo_nombre = "validacion" if validar else "desarrollo"
    tramo = A_TRAMOS[tramo_nombre]
    if validar and validar not in A_HIPOTESIS:
        raise SystemExit(f"Hipótesis desconocida: {validar}")
    hip = {validar: A_HIPOTESIS[validar]} if validar else A_HIPOTESIS
    n_aleat = 1000 if validar else 200
    sin_xlv = [s for s in SECTORES if s != "XLV"]

    w_ew = pesos_igual_peso(pm)
    r_ew, df_ew = _correr_a(px, w_ew, tramo)
    w_spy = pd.DataFrame({"SPY": 1.0}, index=pm.index)
    r_spy, df_spy = _correr_a(px, w_spy, tramo)
    res: dict = {"tramo": tramo_nombre, "periodo": tramo,
                 "controles": {"igual_peso_9": resumen_mensual(r_ew),
                               "SPY": resumen_mensual(r_spy)}}
    nula = _aleatorias_a(px, pm, tramo, n_aleat)
    res["controles"]["aleatorias"] = {"n": n_aleat, "p50": float(np.percentile(nula, 50)),
                                      "p95": float(np.percentile(nula, 95))}
    # Sensibilidad: sin salud (peor sustituto).
    w_ew8 = pesos_igual_peso(pm, sin_xlv)
    r_ew8, _ = _correr_a(px, w_ew8, tramo)
    r_ew_x2, _ = _correr_a(px, w_ew, tramo, costo_mult=2.0)

    series = {"igual_peso_9": r_ew, "SPY": r_spy}
    pesos_out = {}
    for h, prm in hip.items():
        w = pesos_momentum_sectorial(pm, **prm)
        r, df = _correr_a(px, w, tramo)
        met = _metricas_a(r, df, r_ew, w)
        met["percentil_aleatorias"] = float((nula < met["sharpe"]).mean())
        w8 = pesos_momentum_sectorial(pm, **prm, sectores=sin_xlv)
        r8, _ = _correr_a(px, w8, tramo)
        rx2, _ = _correr_a(px, w, tramo, costo_mult=2.0)
        sens = {"sin_salud": {**resumen_mensual(r8), **alfa_hac(r8, r_ew8, RF),
                              "sharpe_control": resumen_mensual(r_ew8)["sharpe"]},
                "costos_x2": {**resumen_mensual(rx2), **alfa_hac(rx2, r_ew_x2, RF),
                              "sharpe_control": resumen_mensual(r_ew_x2)["sharpe"]}}
        met["sensibilidad"] = sens
        c1 = met["sharpe"] > res["controles"]["igual_peso_9"]["sharpe"] and met["t_alfa"] >= 2
        c2 = met["sharpe"] > res["controles"]["aleatorias"]["p95"]
        c3 = all(s["sharpe"] > s["sharpe_control"] and s["t_alfa"] >= 2 for s in sens.values())
        met["criterios"] = {"c1_sharpe_y_alfa": bool(c1), "c2_aleatorias_p95": bool(c2),
                            "c3_robustez": bool(c3)}
        if validar:
            dev = json.loads((salida / "desarrollo_sectores.json").read_text())
            sr_actuales = [dev["hipotesis"][k]["sharpe_mensual"] for k in A_HIPOTESIS]
            b = salida / "desarrollo_industrias.json"
            if b.exists():
                sr_actuales.append(json.loads(b.read_text())["hipotesis"]["I1"]["sharpe_mensual"])
            srs = sharpes_previos() + sr_actuales
            met["psr"] = sharpe_deflactado(r.to_numpy(), N_PRUEBAS, float(np.var(srs, ddof=1)), RF)
            met["n_sharpes_varianza"] = len(srs)
            met["criterios"]["c3_psr"] = bool(met["psr"]["psr"] >= 0.95)
        met["pasa"] = all(met["criterios"].values())
        res.setdefault("hipotesis", {})[h] = met
        series[h] = r
        pesos_out[h] = w.dropna().loc[tramo[0]:tramo[1]]
        anual = r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1)
        met["retorno_por_anio"] = {str(k): round(float(v), 4) for k, v in anual.items()}
        met["sectores_elegidos_por_anio"] = {
            str(y): {k: int(v) for k, v in (g > 0).sum().items() if v > 0}
            for y, g in pesos_out[h].groupby(pesos_out[h].index.year)}
    pd.DataFrame(series).to_csv(salida / f"mensual_sectores_{tramo_nombre}.csv",
                                float_format="%.6g")
    (salida / f"{tramo_nombre}_sectores.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({h: {k: m[k] for k in ("sharpe", "t_alfa", "percentil_aleatorias",
                                             "criterios", "pasa")}
                      for h, m in res["hipotesis"].items()}, indent=1, ensure_ascii=False))
    print("igual peso:", round(res["controles"]["igual_peso_9"]["sharpe"], 3),
          "p95 aleatorias:", round(res["controles"]["aleatorias"]["p95"], 3))


# ----------------------------------------------------------------------------- B

def _regresion_doble(r: pd.Series, ew: pd.Series, h1: pd.Series) -> dict:
    rf = (1 + RF) ** (1 / 12) - 1
    df = pd.concat([r, ew, h1], axis=1).dropna() - rf
    X = sm.add_constant(df.iloc[:, 1:].to_numpy())
    lag = rezago_newey_west(len(df))
    m = sm.OLS(df.iloc[:, 0].to_numpy(), X).fit(cov_type="HAC", cov_kwds={"maxlags": lag})
    return {"alfa_mensual": float(m.params[0]), "t_alfa": float(m.tvalues[0]),
            "beta_universo": float(m.params[1]), "beta_momentum_acciones": float(m.params[2]),
            "t_beta_momentum": float(m.tvalues[2])}


def industrias(salida: Path, cache: Path, validar: bool, dir_sectores: str | None) -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from correr_paso2 import cargar_panel

    from trading_research.seccion_cruzada import SENALES, Panel
    from trading_research.seccion_cruzada.backtest import (backtest_mensual, calcular_elegibles,
                                                           fechas_rebalanceo, selector_por_senal,
                                                           selector_universo)
    from trading_research.seccion_cruzada.estadistica import carteras_aleatorias
    from trading_research.seccion_cruzada.industrias import selector_momentum_industria

    salida.mkdir(parents=True, exist_ok=True)
    tramo_nombre = "validacion" if validar else "desarrollo"
    tramo = B_TRAMOS[tramo_nombre]
    panel = cargar_panel(cache, tramo[1])
    p = panel.precio_ajustado
    reb = fechas_rebalanceo(p.index, *tramo)
    univ = calcular_elegibles(panel, reb)
    ew = backtest_mensual(panel, selector_universo, reb, univ)
    res: dict = {"tramo": tramo_nombre, "periodo": tramo,
                 "controles": {"universo_equiponderado": ew.resumen(RF)}}
    if tramo_nombre == "desarrollo":
        ref = res["controles"]["universo_equiponderado"]["sharpe"]
        res["control_reproduccion_paso2"] = {"sharpe": ref, "esperado": 0.25,
                                             "ok": bool(abs(ref - 0.25) < 0.02)}
        print("Control paso 2:", res["control_reproduccion_paso2"])
        if not res["control_reproduccion_paso2"]["ok"]:
            (salida / "control_fallido.json").write_text(json.dumps(res, indent=2))
            raise SystemExit("El universo equiponderado no reproduce el paso 2: se frena.")

    registro: list = []
    sel = selector_momentum_industria(p, registro=registro)
    i1 = backtest_mensual(panel, sel, reb, univ)
    met = {**i1.resumen(RF), **alfa_hac(i1.r_neto, ew.r_neto, RF)}
    rf = (1 + RF) ** (1 / 12) - 1
    ex = i1.r_neto - rf
    met["sharpe_mensual"] = float(ex.mean() / ex.std(ddof=1))
    tam = dict(zip(reb, i1.periodos["n_acciones"]))
    n_aleat = 1000 if validar else 200
    nula = carteras_aleatorias(panel, reb, univ, tam, n=n_aleat, rf_anual=RF)
    met["percentil_aleatorias"] = float((nula < met["sharpe"]).mean())
    res["controles"]["aleatorias"] = {"n": n_aleat, "p50": float(np.percentile(nula, 50)),
                                      "p95": float(np.percentile(nula, 95))}

    # Robustez al deslistado (las industrias no dependen de la regla: se reusan).
    sens = {}
    for x in (0.0, -1.0):
        pan_x = Panel(panel.precio_ajustado, panel.precio_bruto, panel.volumen,
                      retorno_deslistado=panel.retorno_deslistado, retorno_deslistado_defecto=x)
        sel_x = selector_momentum_industria(p)
        r_x = backtest_mensual(pan_x, sel_x, reb, univ)
        ew_x = backtest_mensual(pan_x, selector_universo, reb, univ)
        sens[f"deslistado_{x:+.0%}"] = {**r_x.resumen(RF), **alfa_hac(r_x.r_neto, ew_x.r_neto, RF),
                                        "sharpe_control": ew_x.resumen(RF)["sharpe"]}
    met["sensibilidad"] = sens

    # Diagnóstico: momentum de acciones 12-1 decil (H1 del paso 2).
    h1 = backtest_mensual(panel, selector_por_senal(panel, SENALES["H1_momentum"], 0.1,
                                                    meses=12, salto=1), reb, univ)
    met["diagnostico_vs_momentum_acciones"] = {
        "h1_sharpe": h1.resumen(RF)["sharpe"],
        "regresion_universo_y_h1": _regresion_doble(i1.r_neto, ew.r_neto, h1.r_neto)}
    tamanos = pd.DataFrame([pd.Series(x["tamanos"]).sort_values(ascending=False).to_numpy()
                            for x in registro])
    met["diagnostico_industrias"] = {
        "acciones_por_industria_mediana": float(np.median(tamanos.to_numpy())),
        "industria_mas_grande_promedio": float(tamanos.iloc[:, 0].mean()),
        "industria_mas_chica_promedio": float(tamanos.iloc[:, -1].mean()),
    }
    c1 = met["sharpe"] > res["controles"]["universo_equiponderado"]["sharpe"] and met["t_alfa"] >= 2
    c2 = met["sharpe"] > res["controles"]["aleatorias"]["p95"]
    # Misma dirección con deslistado 0% y −100%: Sharpe sobre el control y alfa positivo.
    c3 = all(s["sharpe"] > s["sharpe_control"] and s["t_alfa"] > 0 for s in sens.values())
    met["criterios"] = {"c1_sharpe_y_alfa": bool(c1), "c2_aleatorias_p95": bool(c2),
                        "c3_deslistado": bool(c3)}
    if validar:
        dev = json.loads((salida / "desarrollo_industrias.json").read_text())
        sr_act = [dev["hipotesis"]["I1"]["sharpe_mensual"]]
        a = salida / "desarrollo_sectores.json"
        if a.exists():
            sr_act += [v["sharpe_mensual"] for v in json.loads(a.read_text())["hipotesis"].values()]
        srs = sharpes_previos() + sr_act
        met["psr"] = sharpe_deflactado(i1.r_neto.to_numpy(), N_PRUEBAS,
                                       float(np.var(srs, ddof=1)), RF)
        met["criterios"]["c3_psr"] = bool(met["psr"]["psr"] >= 0.95)
    met["pasa"] = all(met["criterios"].values())
    anual = i1.r_neto.groupby(i1.periodos["fin"].dt.year.to_numpy()).apply(
        lambda x: (1 + x).prod() - 1)
    met["retorno_por_anio"] = {str(k): round(float(v), 4) for k, v in anual.items()}
    res["hipotesis"] = {"I1": met}
    res["controles"]["momentum_acciones_h1"] = h1.resumen(RF)

    if dir_sectores:
        res["correspondencia_sectores"] = _correspondencia(p, registro, univ, reb, dir_sectores)

    pd.DataFrame({"I1": i1.r_neto, "universo_equiponderado": ew.r_neto,
                  "momentum_acciones_h1": h1.r_neto}).to_csv(
        salida / f"mensual_industrias_{tramo_nombre}.csv", float_format="%.6g")
    (salida / f"{tramo_nombre}_industrias.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False, default=str))
    print(json.dumps({k: met[k] for k in ("sharpe", "t_alfa", "percentil_aleatorias",
                                           "criterios", "pasa")}, indent=1))
    print("equiponderado:", round(res["controles"]["universo_equiponderado"]["sharpe"], 3))


def _correspondencia(p, registro, univ, reb, dir_sectores) -> dict:
    """Descriptivo: en cada diciembre, sector SPDR más correlacionado con cada industria."""
    from trading_research.seccion_cruzada.industrias import industrias_estadisticas
    px = cargar_sectores(dir_sectores)
    rs = px.pct_change()
    rs = rs[list(SECTORES)].sub(rs["SPY"], axis=0)
    out = {}
    for a in reb:
        h = a - 1
        if p.index[h].month != 12:
            continue
        et = industrias_estadisticas(p, h, univ[a])
        r = p.iloc[h - 252: h + 1][et.index].pct_change(fill_method=None).iloc[1:]
        r = r.sub(r.mean(axis=1), axis=0)
        ind = r.T.groupby(et).mean().T
        c = pd.concat([ind, rs.reindex(ind.index)], axis=1).corr().loc[ind.columns, list(SECTORES)]
        out[str(p.index[h].date())] = {int(k): {"sector": c.loc[k].idxmax(),
                                                "corr": round(float(c.loc[k].max()), 2),
                                                "acciones": int((et == k).sum())}
                                       for k in c.index}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="parte", required=True)
    a = sub.add_parser("sectores")
    a.add_argument("dir_csv")
    a.add_argument("salida", type=Path)
    a.add_argument("--validar", choices=list(A_HIPOTESIS))
    b = sub.add_parser("industrias")
    b.add_argument("salida", type=Path)
    b.add_argument("--cache", type=Path, default=Path("data/eodhd"))
    b.add_argument("--validar", action="store_true")
    b.add_argument("--sectores", default=None)
    x = ap.parse_args()
    if x.parte == "sectores":
        sectores(x.dir_csv, x.salida, x.validar)
    else:
        industrias(x.salida, x.cache, x.validar, x.sectores)


if __name__ == "__main__":
    main()
