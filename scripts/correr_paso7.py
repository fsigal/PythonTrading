"""Paso 7: efectos de calendario sobre el S&P 500 (docs/plan_paso7_calendario.md).

Uso:
    python scripts/correr_paso7.py DIR_CSV SALIDA                  # réplica + desarrollo
    python scripts/correr_paso7.py DIR_CSV SALIDA --validar C1     # una sola vez

DIR_CSV contiene GSPC.INDX.csv, SP500TR.INDX.csv y SPY.US.csv de EODHD
(pedidos con to=2022-12-31). En desarrollo, las series se cortan al
31/12/2005 antes de calcular nada. Nada se lee desde 2023.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from trading_research.backtest.metricas import cagr, drawdown_maximo, sharpe, volatilidad_anual
from trading_research.calendario import (activo_spy_extendido, alfa_diario_hac,
                                         ejecutar_ventana, efecto_hac, posicion_en_mes,
                                         reglas_aleatorias, ventana_c1, ventana_c2,
                                         ventana_c3, vispera_feriado)
from trading_research.riesgo.vol_target import sharpe_deflactado_diario
from trading_research.rotacion.datos import leer_ajustado

COSTO, SLIP, RF = 10.0, 5.0, 0.03
TRAMOS = {"replica": ("1928-01-01", "1987-12-31"),
          "desarrollo": ("1988-01-01", "2005-12-31"),
          "validacion": ("2006-01-01", "2022-12-31")}
REGLAS = {"C1": ventana_c1, "C2": ventana_c2, "C3": ventana_c3}
N_PRUEBAS, N_TODAS = 73, 81
N_ALEATORIAS = int(__import__("os").environ.get("TR_N_ALEATORIAS", 1000))


def cargar(dir_csv: Path, hasta: str) -> tuple[pd.Series, pd.Series]:
    """(precio del índice sin dividendos, retornos del activo SPY extendido)."""
    gspc = leer_ajustado(dir_csv / "GSPC.INDX.csv")
    tr = leer_ajustado(dir_csv / "SP500TR.INDX.csv")
    spy = leer_ajustado(dir_csv / "SPY.US.csv")
    corte = pd.Timestamp(hasta)
    return gspc[gspc.index <= corte], activo_spy_extendido(tr[tr.index <= corte],
                                                           spy[spy.index <= corte])


def tramo(s: pd.Series, nombre: str) -> pd.Series:
    a, b = TRAMOS[nombre]
    return s.loc[a:b]


def ventana_en(regla: str, r: pd.Series, cal_completo: pd.DatetimeIndex) -> pd.Series:
    """La ventana se calcula con el calendario completo disponible (para que la
    última sesión de cada mes y las vísperas sean las reales) y luego se recorta."""
    return REGLAS[regla](cal_completo).reindex(r.index)


def metricas(df: pd.DataFrame) -> dict:
    x = df["r_estrategia"]
    return {"sharpe": sharpe(x, RF), "cagr": cagr(x), "vol": volatilidad_anual(x),
            "dd_max": drawdown_maximo(x), "exposicion": float(df["w"].mean()),
            "operaciones_anio": float(df["giro"].sum() / len(df) * 252),
            "costo_anual": float(df["costo"].sum() / len(df) * 252)}


def evaluar(regla: str, r: pd.Series, cal: pd.DatetimeIndex, nombre_tramo: str,
            rng: np.random.Generator | None) -> dict:
    w = ventana_en(regla, r, cal)
    if w.isna().any():
        raise ValueError("Sesiones del activo fuera del calendario.")
    df = ejecutar_ventana(r, w, COSTO, SLIP, RF)
    bh = r
    ef = efecto_hac(r, w, RF)
    al = alfa_diario_hac(df["r_estrategia"], bh, RF)
    resid = al.pop("residuo")
    out = {"regla": regla, "tramo": nombre_tramo, "desde": str(r.index[0].date()),
           "hasta": str(r.index[-1].date()), "efecto": ef, "estrategia": metricas(df),
           "spy": {"sharpe": sharpe(bh, RF), "cagr": cagr(bh), "vol": volatilidad_anual(bh),
                   "dd_max": drawdown_maximo(bh)}, "alfa": al}

    # Robustez: costos ×2 y sin el año de mayor aporte al alfa.
    df2 = ejecutar_ventana(r, w, 2 * COSTO, 2 * SLIP, RF)
    al2 = alfa_diario_hac(df2["r_estrategia"], bh, RF)
    al2.pop("residuo")
    anio = int(resid.groupby(resid.index.year).sum().idxmax())
    m = r.index.year != anio
    ef3 = efecto_hac(r[m], w[m], RF)
    al3 = alfa_diario_hac(df["r_estrategia"][m], bh[m], RF)
    al3.pop("residuo")
    out["robustez"] = {"costos_x2": {"sharpe": sharpe(df2["r_estrategia"], RF), **al2},
                       "sin_anio": {"anio": anio, "t_b": ef3["t_b"], **al3,
                                    "sharpe": sharpe(df["r_estrategia"][m], RF),
                                    "sharpe_spy": sharpe(bh[m], RF)}}

    if rng is not None and regla in ("C1", "C3"):
        extras = None
        if regla == "C3":
            solo_v = (vispera_feriado(cal).reindex(r.index) > 0) & (ventana_c1(cal).reindex(r.index) == 0)
            mes = pd.Series(r.index.year * 100 + r.index.month, index=r.index)
            extras = solo_v.groupby(mes).sum()
        sr = np.empty(N_ALEATORIAS)
        for k in range(N_ALEATORIAS):
            wa = reglas_aleatorias(r.index, 4, extras, rng)
            sr[k] = sharpe(ejecutar_ventana(r, wa, COSTO, SLIP, RF)["r_estrategia"], RF)
        out["aleatorias"] = {"n": N_ALEATORIAS, "p95": float(np.quantile(sr, 0.95)),
                             "mediana": float(np.median(sr)),
                             "percentil": float(np.mean(sr < out["estrategia"]["sharpe"]))}
    if regla == "C2":
        rot = {}
        for ini in range(1, 13):
            meses = [((ini - 1 + j) % 12) + 1 for j in range(6)]
            wr = pd.Series(np.isin(r.index.month, meses).astype(float), index=r.index)
            rot[ini] = sharpe(ejecutar_ventana(r, wr, COSTO, SLIP, RF)["r_estrategia"], RF)
        out["rotaciones_6m_sharpe_por_mes_inicial"] = rot
    out["_serie"] = df
    return out


def pasa(res: dict) -> dict:
    e, a, s, rb = res["efecto"], res["alfa"], res["estrategia"], res["robustez"]
    c1 = e["b_diario"] > 0 and e["t_b"] >= 2
    c2 = s["sharpe"] > res["spy"]["sharpe"] and a["t_alfa"] >= 2
    if "aleatorias" in res:
        c2 = c2 and s["sharpe"] > res["aleatorias"]["p95"]
    c3 = (rb["costos_x2"]["alfa_diario"] > 0 and rb["costos_x2"]["t_alfa"] >= 1.5
          and rb["sin_anio"]["alfa_diario"] > 0 and rb["sin_anio"]["t_alfa"] >= 1.5
          and rb["sin_anio"]["t_b"] >= 1.5)
    return {"efecto": c1, "estrategia": c2, "robustez": c3, "pasa": c1 and c2 and c3}


def replica(gspc: pd.Series) -> dict:
    """1928–1987, índice sin dividendos. Descriptivo: no decide."""
    r = tramo(gspc.pct_change().dropna(), "replica")
    cal = gspc.index[gspc.index <= pd.Timestamp(TRAMOS["replica"][1])]
    out = {}
    for nombre, f in {"C1": ventana_c1, "C2": ventana_c2, "vispera": vispera_feriado}.items():
        out[nombre] = efecto_hac(r, f(cal).reindex(r.index), rf_anual=0.0)
    out["por_posicion"] = medias_por_posicion(r, cal)
    return out


def medias_por_posicion(r: pd.Series, cal: pd.DatetimeIndex) -> dict:
    p = posicion_en_mes(cal).reindex(r.index)
    res = {}
    for k in range(-5, 0):
        res[str(k)] = float(r[p["fin"] == k].mean())
    for k in range(1, 6):
        res[f"+{k}"] = float(r[p["inicio"] == k].mean())
    res["resto"] = float(r[(p["fin"] < -5) & (p["inicio"] > 5)].mean())
    return {k: v * 1e4 for k, v in res.items()}  # puntos básicos por sesión


def limpiar(x):
    if isinstance(x, dict):
        return {str(k): limpiar(v) for k, v in x.items() if not str(k).startswith("_")}
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir_csv", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--validar", choices=list(REGLAS))
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)

    if a.validar is None:
        gspc, r_all = cargar(a.dir_csv, TRAMOS["desarrollo"][1])
        cal = gspc.index  # mismas sesiones que SP500TR y SPY (verificado)
        r = tramo(r_all, "desarrollo")
        rng = np.random.default_rng(20261201)
        res = {k: evaluar(k, r, cal, "desarrollo", rng) for k in REGLAS}
        sr_d = np.array([res[k]["_serie"]["r_estrategia"] for k in REGLAS])
        rf_d = (1 + RF) ** (1 / 252) - 1
        srs = (sr_d - rf_d).mean(1) / (sr_d - rf_d).std(1, ddof=1)
        var = float(np.var(srs, ddof=1))
        for k in REGLAS:
            res[k]["criterios"] = pasa(res[k])
            x = res[k]["_serie"]["r_estrategia"].to_numpy()
            res[k]["deflactado_diagnostico"] = {
                "N73": sharpe_deflactado_diario(x, N_PRUEBAS, var, RF),
                "N81": sharpe_deflactado_diario(x, N_TODAS, var, RF)}
        series = pd.DataFrame({k: res[k]["_serie"]["r_estrategia"] for k in REGLAS})
        series["SPY"] = r
        series.to_csv(a.salida / "series_desarrollo.csv", float_format="%.8f")
        diag = {"por_posicion_bps": medias_por_posicion(r, cal),
                "por_mes_bps": {int(m): float(v * 1e4) for m, v in
                                r.groupby(r.index.month).mean().items()},
                "var_sharpes_diarios": var}
        (a.salida / "desarrollo.json").write_text(json.dumps(
            limpiar({"reglas": res, "diagnosticos": diag}), indent=2, ensure_ascii=False))
        (a.salida / "replica_1928_1987.json").write_text(json.dumps(
            limpiar(replica(gspc)), indent=2, ensure_ascii=False))
        for k in REGLAS:
            print(k, res[k]["criterios"], round(res[k]["estrategia"]["sharpe"], 3),
                  round(res[k]["spy"]["sharpe"], 3), round(res[k]["alfa"]["t_alfa"], 2),
                  round(res[k]["efecto"]["t_b"], 2))
        return

    dev = json.loads((a.salida / "desarrollo.json").read_text())
    if not dev["reglas"][a.validar]["criterios"]["pasa"]:
        raise SystemExit(f"{a.validar} no pasó desarrollo: no se valida.")
    destino = a.salida / f"validacion_{a.validar}.json"
    if destino.exists():
        raise SystemExit("La validación ya se corrió una vez.")
    gspc, r_all = cargar(a.dir_csv, TRAMOS["validacion"][1])
    r = tramo(r_all, "validacion")
    res = evaluar(a.validar, r, gspc.index, "validacion", np.random.default_rng(20261202))
    x = res.pop("_serie")["r_estrategia"].to_numpy()
    var = dev["diagnosticos"]["var_sharpes_diarios"]
    res["deflactado"] = {"N73": sharpe_deflactado_diario(x, N_PRUEBAS, var, RF),
                         "N81": sharpe_deflactado_diario(x, N_TODAS, var, RF)}
    c = pasa(res)
    res["criterios"] = {"efecto": c["efecto"], "estrategia": c["estrategia"],
                        "deflactado": res["deflactado"]["N73"]["dsr"] >= 0.95}
    res["criterios"]["candidata"] = all(res["criterios"].values())
    destino.write_text(json.dumps(limpiar(res), indent=2, ensure_ascii=False))
    print(res["criterios"])


if __name__ == "__main__":
    main()
