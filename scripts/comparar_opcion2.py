"""Comparación descriptiva de la "opción 2" (sin búsqueda de señales).

Compara cuatro carteras pasivas o de control de riesgo sobre 1998–2022, con
series ya calculadas en el paso 4 (SPY y 60/40 SPY/IEF con rebalanceo mensual,
netas de costos) y la regla V1 del paso 3 (EWMA λ 0,94, objetivo 15%, tope 1,
banda 0,10) aplicada encima:

  * SPY            comprar y mantener
  * SPY + V1       la regla del paper trading actual
  * 60/40          60% SPY / 40% IEF, rebalanceo mensual
  * 60/40 + V1     la misma regla V1 aplicada al valor de la cartera 60/40

No es una prueba de hipótesis: todos los tramos ya fueron observados y no se
elige nada por Sharpe. Sirve para que el usuario elija según su tolerancia a
caídas. No lee datos desde 2023.

Uso:
    python scripts/comparar_opcion2.py SERIES_PASO4_CSV DIRECTORIO_SALIDA
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from trading_research.backtest import metricas as m
from trading_research.riesgo import ejecutar_vol_target, exposicion_vol_target
from trading_research.volatilidad.ewma import LAMBDA_C02, ewma_varianza

COSTO, SLIP = 10.0, 5.0
CALENTAMIENTO = 100
INICIO, FIN = "1998-01-01", "2022-12-31"
TRAMOS = {"1998-2022": (INICIO, FIN), "1998-2012": (INICIO, "2012-12-31"),
          "2013-2022": ("2013-01-01", FIN)}
CRISIS = {"2000-2002 burbuja": ("2000-03-24", "2002-10-09"),
          "2008 crisis financiera": ("2007-10-09", "2009-03-09"),
          "2020 COVID": ("2020-02-19", "2020-03-23"),
          "2022 inflación": ("2022-01-03", "2022-12-30")}


def con_v1(valor: pd.Series) -> pd.DataFrame:
    r = np.log(valor).diff().dropna()
    h0 = float(np.var(r.iloc[:CALENTAMIENTO], ddof=1))
    h = pd.Series(ewma_varianza(r.to_numpy(), h0, LAMBDA_C02)[1:], index=r.index)
    h = h.iloc[CALENTAMIENTO - 1:]  # decisiones desde que hay calentamiento
    w = exposicion_vol_target(h, objetivo=0.15, tope=1.0, banda=0.10)
    return ejecutar_vol_target(valor.loc[w.index], w, COSTO, SLIP)


def metricas(df: pd.DataFrame, rf_efectivo: float = 0.0) -> dict:
    r = df["r_estrategia"] + (1 - df["posicion"]).clip(lower=0) * m.rf_diaria(rf_efectivo)
    anios = len(r) / 252
    return {"cagr": m.cagr(r), "volatilidad": m.volatilidad_anual(r), "sharpe": m.sharpe(r),
            "drawdown_maximo": m.drawdown_maximo(r),
            "exposicion_media": float(df["posicion"].mean()),
            "operaciones_por_anio": float((df["turnover"] > 1e-9).sum() / anios),
            "turnover_anual": float(df["turnover"].sum() / anios),
            "costos_anual": float(df["costo"].sum() / anios),
            "peor_anio": float(r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1).min())}


def main(ruta_series: str, salida: str) -> None:
    s = pd.read_csv(ruta_series, index_col=0, parse_dates=True)
    if s.index.max() > pd.Timestamp(FIN):
        raise ValueError("La serie no debe tener datos desde 2023.")
    corr = {}
    for nombre, col in [("SPY", "SPY"), ("60/40", "60_40")]:
        v = s[col].astype(float)
        base = pd.DataFrame({"r_estrategia": v.pct_change(), "posicion": 1.0,
                             "turnover": 0.0, "costo": 0.0}).iloc[1:]
        corr[nombre] = base
        corr[f"{nombre} + V1"] = con_v1(v)
    # El turnover interno del 60/40 (rebalanceo mensual) ya está neto en su serie.
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    res = {"tramos": {}, "crisis": {}, "anual": {}}
    for t, (a, b) in TRAMOS.items():
        res["tramos"][t] = {k: metricas(df.loc[a:b]) for k, df in corr.items()}
        res["tramos"][t + " efectivo al 3%"] = {k: metricas(df.loc[a:b], 0.03)
                                                for k, df in corr.items() if "V1" in k}
    for c, (a, b) in CRISIS.items():
        res["crisis"][c] = {k: float((1 + df["r_estrategia"].loc[a:b]).prod() - 1)
                            for k, df in corr.items()}
    anual = pd.DataFrame({k: df["r_estrategia"].loc[INICIO:].groupby(
        df.loc[INICIO:].index.year).apply(lambda x: (1 + x).prod() - 1) for k, df in corr.items()})
    res["anual"] = {str(i): row.to_dict() for i, row in anual.iterrows()}
    res["meta"] = {"fuente": Path(ruta_series).name, "regla": "V1 paso 3",
                   "advertencia": "Descriptivo; tramos ya observados. No es evidencia de ventaja."}
    pd.DataFrame({k: df["r_estrategia"].loc[INICIO:].add(1).cumprod() for k, df in corr.items()}
                 ).join(pd.DataFrame({f"w_{k}": df["posicion"].loc[INICIO:]
                                      for k, df in corr.items()})).to_csv(
        out / "series.csv", float_format="%.8g")
    (out / "comparacion.json").write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
