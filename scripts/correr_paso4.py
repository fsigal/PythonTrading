"""Paso 4: rotación entre clases de activos (docs/plan_paso4_rotacion_activos.md).

Desarrollo 1997-06 a 2012, validación 2013–2022. No lee datos desde 2023.

Uso:
    python scripts/correr_paso4.py DIRECTORIO_CSV DIRECTORIO_SALIDA
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from trading_research.backtest import metricas as m
from trading_research.datos import sha256_archivo
from trading_research.riesgo import bootstrap_diferencia_sharpe, sharpe_deflactado_diario
from trading_research.rotacion import (cargar_universo, ejecutar_pesos, pesos_60_40,
                                       pesos_dual_momentum, pesos_igual_peso,
                                       pesos_momentum_top, pesos_tendencia, precios_fin_de_mes)

COSTO, SLIP = 10.0, 5.0
TRAMOS = {"desarrollo": ("1997-06-01", "2012-12-31"),
          "validacion": ("2013-01-01", "2022-12-31")}
HIPOTESIS = {"H1": pesos_dual_momentum, "H2": pesos_tendencia, "H3": pesos_momentum_top}
CONTROLES = {"SPY": lambda pm: pesos_60_40(pm).assign(SPY=1.0, IEF=0.0),
             "60_40": pesos_60_40, "igual_peso": pesos_igual_peso}
N_PRUEBAS, N_SENSIBILIDAD = 3, 73


def metricas(df: pd.DataFrame, w: pd.DataFrame) -> dict:
    r = df["r_estrategia"]
    wt = w.dropna().loc[df.index[0] - pd.offsets.MonthEnd(1):df.index[-1]]
    return {"cagr": m.cagr(r), "volatilidad": m.volatilidad_anual(r), "sharpe": m.sharpe(r),
            "sortino": m.sortino(r), "calmar": m.calmar(r),
            "drawdown_maximo": m.drawdown_maximo(r),
            "turnover_anual": float(df["turnover"].sum() * 252 / len(r)),
            "costo_anual": float(df["costo"].sum() * 252 / len(r)),
            "peso_medio": {k: round(float(v), 4) for k, v in wt.mean().items() if v > 0}}


def main(dir_csv: str, salida: str) -> None:
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    px = cargar_universo(dir_csv)
    pm = precios_fin_de_mes(px)
    fin = TRAMOS["validacion"][1]
    pesos = {k: f(pm) for k, f in {**CONTROLES, **HIPOTESIS}.items()}
    corridas = {k: ejecutar_pesos(px, w, COSTO, SLIP, inicio=TRAMOS["desarrollo"][0], fin=fin)
                for k, w in pesos.items()}

    res: dict = {}
    for tramo, (a, b) in TRAMOS.items():
        sub = {k: df.loc[a:b] for k, df in corridas.items()}
        sr_d = [sub[h]["r_estrategia"].mean() / sub[h]["r_estrategia"].std() for h in HIPOTESIS]
        var_sr = float(np.var(sr_d, ddof=1))
        t = {k: metricas(sub[k], pesos[k]) for k in CONTROLES}
        for h in HIPOTESIS:
            met = metricas(sub[h], pesos[h])
            r = sub[h]["r_estrategia"]
            met["bootstrap_vs_60_40"] = bootstrap_diferencia_sharpe(
                r.to_numpy(), sub["60_40"]["r_estrategia"].to_numpy())
            met["dsr_n3"] = sharpe_deflactado_diario(r, N_PRUEBAS, var_sr)
            met["dsr_n73"] = sharpe_deflactado_diario(r, N_SENSIBILIDAD, var_sr)
            met["criterios"] = {
                "c1_sharpe": bool(met["sharpe"] >= t["60_40"]["sharpe"]
                                  and met["sharpe"] >= t["igual_peso"]["sharpe"]),
                "c2_drawdown": bool(met["drawdown_maximo"] > 0.7 * t["SPY"]["drawdown_maximo"]),
                "c3_dsr": bool(met["dsr_n3"]["dsr"] >= 0.95)}
            t[h] = met
        t["sesiones"] = {"desde": str(sub["SPY"].index[0].date()),
                         "hasta": str(sub["SPY"].index[-1].date()), "n": len(sub["SPY"])}
        res[tramo] = t

    res["veredicto"] = {}
    for h in HIPOTESIS:
        cd, cv = res["desarrollo"][h]["criterios"], res["validacion"][h]["criterios"]
        pv = cv["c1_sharpe"] and cv["c2_drawdown"]
        res["veredicto"][h] = {"pasa_desarrollo": all(cd.values()), "pasa_validacion": pv,
                               "candidata": all(cd.values()) and pv}

    anual = pd.DataFrame({k: df["r_estrategia"].groupby(df.index.year)
                          .apply(lambda x: (1 + x).prod() - 1) for k, df in corridas.items()})
    res["retorno_por_anio"] = {str(i): {k: round(v, 4) for k, v in row.items()}
                               for i, row in anual.iterrows()}
    res["meta"] = {"archivos": {p.name: sha256_archivo(p) for p in sorted(Path(dir_csv).glob("*.csv"))},
                   "ultima_fecha_leida": str(px.index.max().date()),
                   "advertencia": ("SPY 2010–2022 ya se observó en pasos anteriores; "
                                   "la validación no es una muestra virgen para SPY.")}
    pd.DataFrame({k: df["valor"] for k, df in corridas.items()}).to_csv(
        out / "series.csv", float_format="%.8g")
    pd.concat({k: w.dropna() for k, w in pesos.items() if k in HIPOTESIS}, axis=1, sort=True).to_csv(
        out / "pesos_mensuales.csv", float_format="%.4g")
    (out / "resultados.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps({k: res[k] for k in ("veredicto",)}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
