"""Paso 3: volatility targeting sobre SPY (docs/plan_paso3_gestion_riesgo.md).

Tramos ya observados: desarrollo 2014–2019 y validación 2020–2022. No lee datos
desde 2023 (lo impide trading_research.datos).

Uso:
    python scripts/correr_paso3.py RUTA_CSV_EODHD DIRECTORIO_SALIDA
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from trading_research.backtest import metricas as m
from trading_research.datos import cargar_eodhd, retornos_log, sha256_archivo
from trading_research.riesgo import (bootstrap_diferencia_sharpe, ejecutar_vol_target,
                                     exposicion_vol_target, sharpe_deflactado_diario)
from trading_research.volatilidad import pronosticos_c02

SHA_SNAPSHOT = "5264efc014f058349c57027f2964ecb649101f3950939ceda4fcfc38d2f855c7"
COSTO, SLIP = 10.0, 5.0
VARIANTES = {"V1": ("h_ewma", 1.0), "V2": ("h_garch", 1.0),
             "V3": ("h_ewma", 1.5), "V4": ("h_garch", 1.5)}
TRAMOS = {"desarrollo": ("2014-01-01", "2019-12-31"),
          "validacion": ("2020-01-01", "2022-12-31")}
N_PRUEBAS, N_SENSIBILIDAD = 4, 70


def metricas(df: pd.DataFrame) -> dict:
    r = df["r_estrategia"]
    return {"cagr": m.cagr(r), "volatilidad": m.volatilidad_anual(r),
            "sharpe": m.sharpe(r), "sortino": m.sortino(r), "calmar": m.calmar(r),
            "drawdown_maximo": m.drawdown_maximo(r),
            "exposicion_media": float(df["posicion"].mean()),
            "exposicion_min": float(df["posicion"].min()),
            "turnover_anual": float(df["turnover"].sum() * 252 / len(r)),
            "costos_y_financiacion_anual": float(
                (df["costo"].sum() + df.get("financiacion", pd.Series(0.0)).sum())
                * 252 / len(r))}


def main(ruta_csv: str, salida: str) -> None:
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    precios = cargar_eodhd(ruta_csv, "validacion", sha256_esperado=SHA_SNAPSHOT)
    f = pronosticos_c02(retornos_log(precios))
    # h de la fila t+1 usa retornos hasta t: se conoce al cierre de t.
    h_sig = f[["h_ewma", "h_garch"]].shift(-1).dropna()
    # Primera decisión: el cierre previo al primer pronóstico.
    fechas = precios.index
    primera = fechas[fechas.get_loc(f.index[0]) - 1]
    h_sig = pd.concat([f[["h_ewma", "h_garch"]].iloc[[0]].set_axis([primera]), h_sig])
    p = precios["adjusted_close"].loc[primera:h_sig.index[-1]]
    h_sig = h_sig.reindex(p.index)
    assert not h_sig.isna().any().any()

    corridas = {"BH": ejecutar_vol_target(p, pd.Series(1.0, index=p.index), COSTO, SLIP)}
    for v, (col, tope) in VARIANTES.items():
        w = exposicion_vol_target(h_sig[col], objetivo=0.15, tope=tope, banda=0.10)
        corridas[v] = ejecutar_vol_target(p, w, COSTO, SLIP)

    resultados = {}
    for tramo, (a, b) in TRAMOS.items():
        sub = {k: df.loc[a:b] for k, df in corridas.items()}
        bh = sub["BH"]
        sr_d = [sub[v]["r_estrategia"].mean() / sub[v]["r_estrategia"].std() for v in VARIANTES]
        var_sr = float(np.var(sr_d, ddof=1))
        res = {"BH": metricas(bh)}
        for v in VARIANTES:
            df = sub[v]
            met = metricas(df)
            c = met["exposicion_media"]
            const = pd.DataFrame({"r_estrategia": c * bh["r_activo"]
                                  - max(c - 1, 0) * m.rf_diaria(0.035),
                                  "posicion": c, "turnover": 0.0, "costo": 0.0})
            met["control_constante"] = metricas(const)
            met["bootstrap_vs_BH"] = bootstrap_diferencia_sharpe(
                df["r_estrategia"].to_numpy(), bh["r_estrategia"].to_numpy())
            met["dsr_n4"] = sharpe_deflactado_diario(df["r_estrategia"], N_PRUEBAS, var_sr)
            met["dsr_n70"] = sharpe_deflactado_diario(df["r_estrategia"], N_SENSIBILIDAD, var_sr)
            dd, dd_bh, dd_c = (met["drawdown_maximo"], res["BH"]["drawdown_maximo"],
                               met["control_constante"]["drawdown_maximo"])
            met["criterios"] = {
                "c1_drawdown": bool(dd > 0.8 * dd_bh and dd > dd_c),
                "c2_sharpe": bool(met["sharpe"] >= res["BH"]["sharpe"]),
                "c3_dsr": bool(met["dsr_n4"]["dsr"] >= 0.95),
            }
            res[v] = met
        resultados[tramo] = res

    for v in VARIANTES:
        cd = resultados["desarrollo"][v]["criterios"]
        cv = resultados["validacion"][v]["criterios"]
        resultados.setdefault("veredicto", {})[v] = {
            "pasa_desarrollo": all(cd.values()),
            "pasa_validacion": cv["c1_drawdown"] and cv["c2_sharpe"],
            "candidata": all(cd.values()) and cv["c1_drawdown"] and cv["c2_sharpe"]}

    anual = pd.DataFrame({k: df["r_estrategia"].loc["2014":].groupby(
        df.loc["2014":].index.year).apply(lambda x: (1 + x).prod() - 1)
        for k, df in corridas.items()})
    resultados["retorno_por_anio"] = {str(i): row.to_dict() for i, row in anual.iterrows()}
    resultados["meta"] = {"archivo": Path(ruta_csv).name, "sha256": sha256_archivo(ruta_csv),
                          "ultima_fecha_leida": str(precios.index.max().date()),
                          "advertencia": "Tramos ya observados en el proyecto; no es evidencia confirmatoria."}
    pd.DataFrame({k: df["valor"] for k, df in corridas.items()}).join(
        pd.DataFrame({f"w_{k}": df["posicion"] for k, df in corridas.items()})
    ).to_csv(out / "series.csv", float_format="%.8g")
    (out / "resultados.json").write_text(json.dumps(resultados, indent=2, ensure_ascii=False))
    print(json.dumps(resultados, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
