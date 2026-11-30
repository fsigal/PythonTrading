"""Replay histórico del motor diario (prueba de funcionamiento, NO prospectivo).

Recorre día por día las sesiones desde un inicio autorizado: con la información
hasta el cierre de t genera la recomendación para t+1, la agrega a un registro
propio (simulando que se registró a las 18:00 de Nueva York de t) y al final
simula la cartera contra Buy & Hold con el mismo código que el motor diario.

El registro del replay vive en --salida y nunca se mezcla con el registro
prospectivo (registro/paper_trading/, rama registro-paper-trading).

    EODHD_API_TOKEN=... python scripts/replay_motor.py --inicio 2026-10-17 --salida DIR
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd

from trading_research.datos.prospectivo import descargar_prospectivo
from trading_research.gobernanza import exigir_autorizacion
from trading_research.paper_trading import agregar, decidir, huella_precios, leer_registro, simular
from trading_research.paper_trading.registro import NUEVA_YORK


def pct(x: float) -> str:
    return f"{100 * x:.2f}%".replace(".", ",")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inicio", type=date.fromisoformat, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    args = ap.parse_args()
    exigir_autorizacion("paper_trading")

    p = descargar_prospectivo("SPY.US", inicio_muestra=args.inicio)["adjusted_close"]
    args.salida.mkdir(parents=True, exist_ok=True)
    ruta = args.salida / "registro_replay.jsonl"
    if ruta.exists():
        ruta.unlink()

    vigente = None
    for t in p.index[p.index.date >= args.inicio]:
        sub = p.loc[:t]
        d = decidir(sub, vigente)
        ahora = datetime.combine(t.date(), time(18, 0), tzinfo=NUEVA_YORK)
        agregar(ruta, d, huella_precios(sub), version_codigo="replay", ahora=ahora)
        vigente = d.exposicion

    entradas = leer_registro(ruta)
    sim = simular(p, entradas)
    diario = sim["diario"]
    tabla = pd.DataFrame([{
        "fecha_decision": e["fecha_decision"], "accion": e["accion"],
        "exposicion": e["exposicion"], "exposicion_deseada": e["exposicion_deseada"],
        "sigma_anual": e["sigma_anual"]} for e in entradas]).set_index("fecha_decision")
    tabla.to_csv(args.salida / "recomendaciones.csv", float_format="%.6f")
    diario.to_csv(args.salida / "diario.csv", float_format="%.8f")
    mt = sim["metricas"]
    (args.salida / "resumen.json").write_text(json.dumps(
        {"inicio": str(args.inicio), "sesiones_decision": len(entradas),
         "metricas": mt, "cambios": int((tabla["accion"] != "mantener").sum())},
        indent=2, ensure_ascii=False), encoding="utf-8")

    c, b = mt["cartera"], mt["buy_hold"]
    lineas = [
        f"# Replay histórico del motor V1 desde el {args.inicio}",
        "",
        "**Prueba de funcionamiento, no evidencia prospectiva:** las recomendaciones se "
        "generaron hoy con datos pasados, simulando el horario de registro.",
        "",
        f"- Decisiones: {len(entradas)} (del {entradas[0]['fecha_decision']} al "
        f"{entradas[-1]['fecha_decision']}); sesiones con resultado: {mt['sesiones']}.",
        f"- Cambios de posición: {int((tabla['accion'] != 'mantener').sum())}; "
        f"exposición media {pct(mt['exposicion_media'])}; costos {pct(mt['costos_acumulados'])}.",
        "",
        "| | Cartera V1 | Buy & Hold |", "|---|---|---|",
        f"| Retorno acumulado | {pct(c['retorno_acumulado'])} | {pct(b['retorno_acumulado'])} |",
        f"| Drawdown máximo | {pct(c['drawdown_maximo'])} | {pct(b['drawdown_maximo'])} |",
    ]
    if "sharpe" in c:
        lineas += [f"| Volatilidad anual | {pct(c['volatilidad'])} | {pct(b['volatilidad'])} |",
                   f"| Sharpe (rf 3%) | {c['sharpe']:.2f} | {b['sharpe']:.2f} |"]
    lineas += ["", "## Recomendaciones con cambio de posición", "",
               "| Fecha | Acción | Exposición | σ pronosticada |", "|---|---|---|---|"]
    for f, r in tabla[tabla["accion"] != "mantener"].iterrows():
        lineas.append(f"| {f} | {r['accion']} | {pct(r['exposicion'])} | {pct(r['sigma_anual'])} |")
    texto = "\n".join(lineas) + "\n"
    (args.salida / "reporte.md").write_text(texto, encoding="utf-8")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
