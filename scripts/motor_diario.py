"""Motor diario: recomendación de la cartera 60/40 + V1 (o SPY + V1) y paper trading.

Por defecto (--cartera 6040, elegida el 01/12/2026) recomienda los pesos de
SPY, IEF y efectivo de la cartera 60/40 con la regla V1 encima
(trading_research.paper_trading.cartera_6040) y la registra en
registro/paper_trading/recomendaciones_6040.jsonl. --cartera spy mantiene la
regla anterior (V1 sobre SPY, registro recomendaciones.jsonl).

Correr después del cierre de la bolsa (los datos de EODHD del día suelen estar
desde ~18:00 de Nueva York) y antes de la apertura siguiente:

    EODHD_API_TOKEN=... python scripts/motor_diario.py [--salida DIR] [--sin-registrar]

1. Descarga SPY: 100 retornos de calentamiento previos al 2026-10-17 (solo
   como insumo de la EWMA) y toda la muestra prospectiva.
2. Calcula la exposición con la regla V1 del paso 3.
3. La agrega al registro prospectivo encadenado (registro/paper_trading/).
   Si esa fecha ya está registrada no hace nada; si ya pasó la apertura
   siguiente, no la registra.
4. Simula la cartera con las recomendaciones registradas y la compara con
   Buy & Hold. Escribe reporte.md, estado.json y diario.csv en --salida.

Paper trading: no hay dinero real ni broker (broker_execution = DISABLED).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from trading_research.datos.prospectivo import descargar_prospectivo
from trading_research.paper_trading import ID_REGLA_6040, decidir_6040, indice_6040, simular_6040
from trading_research.gobernanza import ESTADO_OPERATIVO, exigir_autorizacion
from trading_research.paper_trading import (RegistroFueraDePlazoError, agregar, decidir,
                                            huella_precios, leer_registro, simular)
from trading_research.paper_trading.registro import exposicion_vigente

RAIZ = Path(__file__).resolve().parents[1]
REGISTRO = RAIZ / "registro" / "paper_trading" / "recomendaciones.jsonl"
REGISTRO_6040 = RAIZ / "registro" / "paper_trading" / "recomendaciones_6040.jsonl"
ACCIONES = {"comprar": "COMPRAR", "vender": "VENDER", "mantener": "MANTENER"}


def version_codigo() -> str | None:
    try:
        rev = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True).stdout.strip()
        sucio = subprocess.run(["git", "-C", str(RAIZ), "status", "--porcelain", "--", "src"],
                               capture_output=True, text=True).stdout.strip()
        return rev + ("-modificado" if sucio else "")
    except Exception:
        return None


def pct(x: float) -> str:
    return f"{100 * x:.1f}%".replace(".", ",")


def reporte(decision, estado_registro: str, sim: dict | None, entradas: list[dict]) -> str:
    d = decision
    lineas = [
        f"# Paper trading SPY — regla V1 (volatility targeting 15%)",
        "",
        f"**Recomendación con el cierre del {d.fecha_decision}: {ACCIONES[d.accion]}.** "
        f"Exposición a SPY: {pct(d.exposicion_previa)} → **{pct(d.exposicion)}** "
        f"(resto en efectivo).",
        "",
        f"- Volatilidad anual pronosticada (EWMA λ = 0,94): {pct(d.sigma_anual)}; "
        f"exposición deseada {pct(d.exposicion_deseada)}, banda ±10 puntos.",
        f"- Historia usada: {d.n_retornos} retornos (100 de calentamiento previos al 17/10/2026); "
        f"peso del valor inicial {pct(d.peso_valor_inicial)}.",
        f"- Registro: {estado_registro}",
        "",
        "Simulación sin dinero real. No es asesoramiento financiero: la regla no pasó "
        "los criterios del paso 3 y se evalúa aquí de forma prospectiva.",
        "",
    ]
    if sim is None:
        lineas += ["Todavía no hay recomendaciones válidas para simular.", ""]
    else:
        mt = sim["metricas"]
        lineas += [f"## Cartera simulada desde el {sim['inicio']} ({mt['sesiones']} sesiones)", "",
                   "| | Cartera V1 | Buy & Hold |", "|---|---|---|"]
        c, b = mt["cartera"], mt["buy_hold"]
        lineas.append(f"| Retorno acumulado | {pct(c['retorno_acumulado'])} | "
                      f"{pct(b['retorno_acumulado'])} |")
        if "drawdown_maximo" in c:
            lineas.append(f"| Drawdown máximo | {pct(c['drawdown_maximo'])} | "
                          f"{pct(b['drawdown_maximo'])} |")
        if "sharpe" in c:
            lineas.append(f"| Volatilidad anual | {pct(c['volatilidad'])} | {pct(b['volatilidad'])} |")
            lineas.append(f"| Sharpe (rf 3%) | {c['sharpe']:.2f} | {b['sharpe']:.2f} |")
        if mt["sesiones"]:
            lineas += ["", f"Exposición media {pct(mt['exposicion_media'])}; "
                           f"costos acumulados {pct(mt['costos_acumulados'])}."]
        lineas.append("")
    lineas += ["## Últimas recomendaciones", "",
               "| Fecha | Acción | Exposición | σ pronosticada | Registrada (UTC) | Válida |",
               "|---|---|---|---|---|---|"]
    marcadas = sim["entradas"] if sim else [{**e, "valida": None, "motivo": ""} for e in entradas]
    for e in marcadas[-15:][::-1]:
        val = "sí" if e["valida"] else ("no" if e["valida"] is False else "—")
        lineas.append(f"| {e['fecha_decision']} | {e['accion']} | {pct(e['exposicion'])} | "
                      f"{pct(e['sigma_anual'])} | {e['registrado_en']} | {val} |")
    return "\n".join(lineas) + "\n"


def reporte_6040(decision, extra: dict, estado_registro: str, sim: dict | None,
                 entradas: list[dict]) -> str:
    d = decision
    accion = ACCIONES[d.accion]
    if d.accion == "mantener" and extra["rebalancear"]:
        accion = "REBALANCEAR (primer día del mes)"
    lineas = [
        "# Paper trading — cartera 60/40 (SPY/IEF) con regla V1",
        "",
        f"**Recomendación con el cierre del {d.fecha_decision}: {accion}.** "
        f"Parte de riesgo {pct(d.exposicion_previa)} → **{pct(d.exposicion)}**.",
        "",
        "| Activo | Peso objetivo |", "|---|---|",
        f"| SPY | {pct(extra['peso_spy'])} |",
        f"| IEF | {pct(extra['peso_ief'])} |",
        f"| Efectivo | {pct(extra['peso_efectivo'])} |",
        "",
        "Solo hay que operar si la acción es COMPRAR, VENDER o REBALANCEAR; con "
        "MANTENER no se toca nada.",
        "",
        f"- Volatilidad anual pronosticada del 60/40 (EWMA λ = 0,94): {pct(d.sigma_anual)}; "
        f"exposición deseada {pct(d.exposicion_deseada)} (objetivo 15%, banda ±10 puntos).",
        f"- Historia usada: {d.n_retornos} retornos (100 de calentamiento previos al 17/10/2026).",
        f"- Registro: {estado_registro}",
        "",
        "Simulación sin dinero real. No es asesoramiento financiero.",
        "",
    ]
    if sim is None:
        lineas += ["Todavía no hay recomendaciones válidas para simular.", ""]
    else:
        mt = sim["metricas"]
        c, b, s_ = mt["cartera"], mt["60_40"], mt["spy"]
        lineas += [f"## Cartera simulada desde el {sim['inicio']} ({mt['sesiones']} sesiones)", "",
                   "| | 60/40 + V1 | 60/40 sin regla | SPY |", "|---|---|---|---|",
                   f"| Retorno acumulado | {pct(c['retorno_acumulado'])} | "
                   f"{pct(b['retorno_acumulado'])} | {pct(s_['retorno_acumulado'])} |"]
        if "drawdown_maximo" in c:
            lineas.append(f"| Caída máxima | {pct(c['drawdown_maximo'])} | "
                          f"{pct(b['drawdown_maximo'])} | {pct(s_['drawdown_maximo'])} |")
        if "sharpe" in c:
            lineas.append(f"| Sharpe (rf 3%) | {c['sharpe']:.2f} | {b['sharpe']:.2f} | "
                          f"{s_['sharpe']:.2f} |")
        lineas.append("")
    lineas += ["## Últimas recomendaciones", "",
               "| Fecha | Acción | Riesgo | SPY | IEF | Rebalanceo | Registrada (UTC) | Válida |",
               "|---|---|---|---|---|---|---|---|"]
    marcadas = sim["entradas"] if sim else [{**e, "valida": None} for e in entradas]
    for e in marcadas[-15:][::-1]:
        val = "sí" if e["valida"] else ("no" if e["valida"] is False else "—")
        lineas.append(f"| {e['fecha_decision']} | {e['accion']} | {pct(e['exposicion'])} | "
                      f"{pct(e['peso_spy'])} | {pct(e['peso_ief'])} | "
                      f"{'sí' if e['rebalancear'] else 'no'} | {e['registrado_en']} | {val} |")
    return "\n".join(lineas) + "\n"


def registrar(args, ruta, decision, huella, **kw) -> str:
    if args.sin_registrar:
        return "no registrada (--sin-registrar)."
    try:
        nueva = agregar(ruta, decision, huella, version_codigo(), **kw)
        return ("ya estaba registrada; sin cambios." if nueva is None
                else f"registrada {nueva['registrado_en']} (hash {nueva['hash'][:12]}).")
    except RegistroFueraDePlazoError as e:
        return f"NO registrada: {e}"


def main_6040(args) -> int:
    ruta = args.registro or REGISTRO_6040
    px = pd.DataFrame({a: descargar_prospectivo(f"{a}.US")["adjusted_close"]
                       for a in ("SPY", "IEF")})
    if px.isna().any().any():
        raise SystemExit("SPY e IEF no tienen las mismas fechas en EODHD; no se recomienda hoy.")
    entradas = leer_registro(ruta)
    decision, extra = decidir_6040(px, exposicion_vigente(entradas))
    estado = registrar(args, ruta, decision, huella_precios(indice_6040(px)),
                       regla=ID_REGLA_6040, extra=extra)
    entradas = leer_registro(ruta)
    sim = simular_6040(px, entradas) if entradas else None
    args.salida.mkdir(parents=True, exist_ok=True)
    texto = reporte_6040(decision, extra, estado, sim, entradas)
    (args.salida / "reporte.md").write_text(texto, encoding="utf-8")
    resumen = {"cartera": "60/40 + V1", "decision": {**decision.__dict__, **extra},
               "estado_registro": estado,
               "simulacion": None if sim is None else {
                   "inicio": sim["inicio"], "metricas": sim["metricas"],
                   "entradas_invalidas": [e["fecha_decision"] for e in sim["entradas"]
                                          if not e["valida"]]}}
    (args.salida / "estado.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    if sim is not None:
        sim["diario"].to_csv(args.salida / "diario.csv", float_format="%.8f")
    print(texto)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cartera", choices=["6040", "spy"], default="6040")
    ap.add_argument("--registro", type=Path, default=None)
    ap.add_argument("--salida", type=Path, default=RAIZ / "data" / "paper_trading")
    ap.add_argument("--sin-registrar", action="store_true",
                    help="Calcula y reporta sin escribir en el registro.")
    args = ap.parse_args()

    exigir_autorizacion("paper_trading")
    assert ESTADO_OPERATIVO["broker_execution"] == "DISABLED"
    if args.cartera == "6040":
        return main_6040(args)
    args.registro = args.registro or REGISTRO

    precios = descargar_prospectivo("SPY.US")
    p = precios["adjusted_close"]
    entradas = leer_registro(args.registro)
    decision = decidir(p, exposicion_vigente(entradas))

    estado = registrar(args, args.registro, decision, huella_precios(p))
    entradas = leer_registro(args.registro)

    sim = simular(p, entradas) if entradas else None
    args.salida.mkdir(parents=True, exist_ok=True)
    texto = reporte(decision, estado, sim, entradas)
    (args.salida / "reporte.md").write_text(texto, encoding="utf-8")
    resumen = {"decision": decision.__dict__, "estado_registro": estado,
               "simulacion": None if sim is None else {
                   "inicio": sim["inicio"], "metricas": sim["metricas"],
                   "entradas_invalidas": [e["fecha_decision"] for e in sim["entradas"]
                                          if not e["valida"]]}}
    (args.salida / "estado.json").write_text(
        json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    if sim is not None:
        sim["diario"].to_csv(args.salida / "diario.csv", float_format="%.8f")
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
