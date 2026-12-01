# trading-research (Python)

Migración a Python del framework de investigación cuantitativa desarrollado en R
(SPY, validación walk-forward, candidato C02 GARCH(1,1) vs. EWMA).

**Estado operativo:** ninguna estrategia está autorizada para operar.
`signal_eligible = FALSE`, `broker_execution = DISABLED` (ver `trading_research.gobernanza`).

## Estructura

| Módulo | Contenido |
|---|---|
| `datos` | Carga del snapshot EODHD, controles fail-closed, SHA256 y **bloqueo de muestras** (todo dato desde 01/01/2023 se descarta al leer; pedir esos segmentos lanza error). |
| `volatilidad` | EWMA (λ = 0,94), GARCH(1,1) por MV gaussiana con BFGS y 3 puntos iniciales, pronósticos walk-forward C02 (ventana 1.000, reestimación cada 21 sesiones). |
| `evaluacion` | QLIKE y prueba unilateral H0: E(d_t) ≤ 0 con varianza HAC Newey-West. |
| `senales` | Moving Average Crossover y Buy & Hold. |
| `backtest` | Motor diario (posición con un día de rezago, costos, slippage, turnover) y métricas: CAGR, volatilidad, Sharpe, Sortino, Calmar, drawdown máximo. |
| `validacion` | Walk-forward anual con ventana expansiva para elegir parámetros de MAC (reproduce V2.2). |
| `seccion_cruzada` | Paso 2: universo con deslistadas, señales (momentum, baja volatilidad, momentum ajustado, reversión), backtest mensual con costos y deslistados, alfa HAC, carteras aleatorias y Sharpe deflactado. Ver `docs/plan_paso2_seccion_cruzada.md`. |
| `seccion_cruzada.dividendos` | Paso 5: rendimiento por dividendos 12 meses (sin anticipación, splits, especiales). Resultado negativo en desarrollo, ver `docs/resultados_paso5.md`. |
| `sectores`, `seccion_cruzada.industrias` | Paso 6: momentum entre 9 sectores (SPDR + Fidelity Select antes de 1999) e industrias estadísticas por correlación. Ninguna hipótesis pasa desarrollo, ver `docs/resultados_paso6.md`. |
| `calendario` | Paso 7: cambio de mes, noviembre–abril y vísperas de feriado sobre SPY. El efecto de cambio de mes existe pero no cubre los costos; ninguna regla pasa desarrollo, ver `docs/resultados_paso7.md`. |
| `datos.sharadar`, `seccion_cruzada.balances` | Paso 8: tablas de Sharadar (key en `SHARADAR_API_KEY`, corte duro 2022) y señales point-in-time de balances: EBIT/EV, ganancia bruta/activos y su combinación. Plan en `docs/plan_paso8_balances.md`; script `scripts/correr_paso8.py`. |
| `seccion_cruzada.ensamble` | Paso 9: ensamble de valor, rentabilidad, momentum y baja volatilidad con pesos iguales, probado una sola vez en la muestra bloqueada 2023–2026 (`datos.particiones.autorizar_apertura` exige el plan aprobado). No pasa: Sharpe igual al equiponderado y muy debajo de SPY. Ver `docs/resultados_paso9.md`. |
| `riesgo` | Paso 3: volatility targeting sobre SPY (exposición por volatilidad pronosticada, financiación del apalancamiento, bootstrap de ΔSharpe, Sharpe deflactado diario). Ver `docs/resultados_paso3.md`. |
| `paper_trading` | Motor diario: recomendación de la cartera 60/40 (SPY/IEF) con la regla V1 (por defecto; `--cartera spy` para V1 sobre SPY), registro prospectivo encadenado por hash y cartera simulada contra Buy & Hold. Ver `docs/plan_paper_trading.md`. |
| `gobernanza` | Indicadores de estado operativo y bloqueo por defecto. |

Pendiente: descargar el universo NYSE de EODHD (`scripts/correr_paso2.py --descargar`, requiere `EODHD_API_TOKEN`) y correr las hipótesis del paso 2.

## Motor diario (paper trading)

```bash
EODHD_API_TOKEN=... python scripts/motor_diario.py --salida /ruta/reportes
```

Corre después del cierre; agrega la recomendación a `registro/paper_trading/` y
escribe `reporte.md`, `estado.json` y `diario.csv`. Sin dinero real ni broker.

## Uso

```bash
pip install -e ".[dev]"
pytest                                   # pruebas con datos sintéticos
TR_EODHD_CSV=/ruta/al/snapshot.csv pytest   # además verifica el snapshot real
```

Los datos de EODHD **no se versionan** (licencia de uso personal). El repositorio
guarda solo su huella SHA256 en `tests/test_datos.py`.

## Independencia respecto de R

GARCH y EWMA se escribieron a partir de las fórmulas del documento del proyecto,
sin consultar el código R. La única información de R utilizada son los
resultados numéricos publicados de V12.39/V12.41B, que se usan como valores de
comparación. Ver `docs/decisiones.md`.
