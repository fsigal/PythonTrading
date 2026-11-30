"""Corrida del paso 2 (sección cruzada en la NYSE).

Uso:
    EODHD_API_TOKEN=... python scripts/correr_paso2.py --descargar   # baja y cachea
    python scripts/correr_paso2.py                                   # desarrollo 2001–2015
    python scripts/correr_paso2.py --validacion H1_momentum:meses=12,salto=1

En desarrollo se prueba toda la grilla registrada y se guardan todos los Sharpe
(para el Sharpe deflactado). La validación 2016–2022 se corre UNA vez por
hipótesis, con los parámetros fijados en desarrollo.
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from trading_research.datos.universo_eodhd import (
    CACHE_DEFECTO, armar_paneles, cargar_guardados, descargar_universo, lista_simbolos,
)
from trading_research.datos.limpieza import limpiar
from trading_research.seccion_cruzada import SENALES, Panel, alfa_hac, sharpe_deflactado
from trading_research.seccion_cruzada.backtest import (
    backtest_mensual, calcular_elegibles, fechas_rebalanceo, selector_por_senal, selector_universo,
)
from trading_research.seccion_cruzada.estadistica import carteras_aleatorias

DESARROLLO = ("2001-01-01", "2015-12-31")
VALIDACION = ("2016-01-01", "2022-12-31")

GRILLA = {
    "H1_momentum": {"meses": [6, 9, 12], "salto": [0, 1]},
    "H2_volatilidad_baja": {"ventana": [63, 126, 252]},
    "H3_momentum_ajustado": {"meses": [6, 9, 12], "salto": [0, 1]},
    "H4_reversion": {"meses": [1]},
}
FRACCIONES = [0.1, 0.2]


def combinaciones():
    for h, g in GRILLA.items():
        claves = list(g)
        for vals in itertools.product(*(g[c] for c in claves)):
            for f in FRACCIONES:
                yield h, dict(zip(claves, vals)), f


def cargar_panel(cache: Path, hasta: str) -> Panel:
    """Arma y limpia el panel (con caché en disco), y lo corta en `hasta`."""
    ruta = cache / "panel_limpio.pkl"
    if ruta.exists():
        aj, br, vo, info = pd.read_pickle(ruta)
    else:
        aj, br, vo = armar_paneles(cargar_guardados(cache))
        aj, br, vo, info = limpiar(aj, br, vo, lista_simbolos(cache))
        pd.to_pickle((aj, br, vo, info), ruta)
    resumen = {k: v for k, v in info.items() if k != "sin_deslistado"}
    print("Limpieza:", resumen)
    aj, br, vo = (df.loc[:hasta] for df in (aj, br, vo))
    vivos = aj.columns[aj.notna().any().to_numpy()]
    aj, br, vo = aj[vivos], br[vivos], vo[vivos]
    # Tramos cortados por error de datos: no son deslistados.
    override = pd.Series(0.0, index=[c for c in info["sin_deslistado"] if c in vivos])
    return Panel(aj, br, vo, retorno_deslistado=override)


def correr(panel: Panel, periodo: tuple[str, str], combos, n_aleatorias: int) -> list[dict]:
    reb = fechas_rebalanceo(panel.precio_ajustado.index, *periodo)
    univ = calcular_elegibles(panel, reb)
    ew = backtest_mensual(panel, selector_universo, reb, univ)
    filas = [{"hipotesis": "universo_equiponderado", **ew.resumen()}]
    for h, params, f in combos:
        res = backtest_mensual(panel, selector_por_senal(panel, SENALES[h], f, **params), reb, univ)
        fila = {"hipotesis": h, "params": params, "fraccion": f, **res.resumen(),
                **alfa_hac(res.r_neto, ew.r_neto), "_r": res.r_neto.to_numpy()}
        if n_aleatorias:
            tam = dict(zip(reb, res.periodos["n_acciones"]))
            nula = carteras_aleatorias(panel, reb, univ, tam, n=n_aleatorias)
            fila["percentil_aleatorias"] = float((nula < fila["sharpe"]).mean())
        filas.append(fila)
    return filas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=CACHE_DEFECTO)
    ap.add_argument("--descargar", action="store_true")
    ap.add_argument("--validacion", nargs="*", help="hipotesis:clave=valor,...;fraccion")
    ap.add_argument("--aleatorias", type=int, default=0)
    ap.add_argument("--salida", type=Path, default=Path("data/resultados_paso2"))
    a = ap.parse_args()

    if a.descargar:
        descargar_universo(lista_simbolos(a.cache), a.cache)
        return

    a.salida.mkdir(parents=True, exist_ok=True)
    if a.validacion is None:
        panel = cargar_panel(a.cache, DESARROLLO[1])
        filas = correr(panel, DESARROLLO, list(combinaciones()), a.aleatorias)
        srs = [np.mean(f["_r"]) / np.std(f["_r"], ddof=1) for f in filas[1:]]
        for f in filas[1:]:
            f.update(sharpe_deflactado(f["_r"], len(srs), float(np.var(srs, ddof=1))))
        nombre = "desarrollo.json"
    else:
        panel = cargar_panel(a.cache, VALIDACION[1])
        combos = []
        for spec in a.validacion:
            h, _, resto = spec.partition(":")
            kv, _, fr = resto.partition(";")
            params = {k: int(v) for k, v in (p.split("=") for p in kv.split(",") if p)}
            combos.append((h, params, float(fr or 0.1)))
        filas = correr(panel, VALIDACION, combos, a.aleatorias or 1000)
        nombre = "validacion.json"
    for f in filas:
        f.pop("_r", None)
    (a.salida / nombre).write_text(json.dumps(filas, indent=2, default=str))
    print(pd.DataFrame(filas).drop(columns=["params"], errors="ignore").to_string())


if __name__ == "__main__":
    main()
