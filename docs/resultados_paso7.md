# Paso 7 — Resultados: efectos de calendario (desarrollo 1988–2005)

Plan: `docs/plan_paso7_calendario.md`, aprobado el 01/12/2026 antes de correr.
Corrida: `python scripts/correr_paso7.py DIR_CSV SALIDA` (≈ 20 s). Datos EODHD
`GSPC.INDX`, `SP500TR.INDX` y `SPY.US` pedidos hasta el 31/12/2022.

**Conclusión: ninguna regla pasa desarrollo. La validación 2006–2022 no se
corre.** El efecto de cambio de mes existe y sobrevive a su publicación, pero
entrar y salir del mercado cada mes cuesta más de lo que rinde.

## 1. Réplica 1928–1987 (índice sin dividendos, descriptiva)

El código reproduce lo publicado: las sesiones −1 a +3 rinden 15,3 pb por día
contra −0,5 pb el resto (t = 6,5), y las vísperas de feriado 34,7 pb contra
1,3 pb (t = 6,7). Noviembre–abril contra mayo–octubre: t = 0,84.

## 2. Desarrollo 1988–2005 (SPY con historia del índice con dividendos)

| | C1 cambio de mes | C2 nov–abr | C3 C1 + vísperas | SPY |
|---|---|---|---|---|
| Efecto: t-HAC de la ventana | **2,69** | 1,28 | **2,74** | |
| Retorno en ventana / fuera (pb por sesión) | 13,7 / 2,8 | 6,7 / 3,2 | 13,1 / 2,7 | |
| Sharpe neto | 0,32 | 0,58 | 0,18 | 0,57 |
| CAGR neto | 5,2% | 9,2% | 4,1% | 11,6% |
| Volatilidad | 7,4% | 11,3% | 7,7% | 16,5% |
| Drawdown máximo | −19% | −26% | −21% | −48% |
| Exposición | 19% | 49% | 21% | 100% |
| Operaciones por año / costo anual | 24 / 3,6% | 2 / 0,3% | 33 / 5,0% | |
| Alfa anual contra SPY (t-HAC) | 0,5% (0,34) | 2,2% (1,20) | −0,6% (−0,37) | |
| Percentil entre 1.000 reglas aleatorias | 100 | — | 100 | |
| Costos ×2: alfa (t) | −3,0% (−1,91) | 1,8% (1,02) | −5,4% (−3,36) | |
| Sin el año de mayor aporte: alfa (t) | −0,3% (−0,17), sin 1990 | 1,3% (0,73), sin 1998 | −1,3% (−0,80), sin 1990 | |
| Sharpe deflactado (N = 73 / 81), diagnóstico | 0,25 / 0,24 | 0,65 / 0,64 | 0,10 / 0,10 | |
| **Pasa desarrollo** | **No** (estrategia, robustez) | **No** (los tres) | **No** (estrategia, robustez) | |

Lectura:
- **C1 y C3:** el efecto está (criterio 1 cumplido) y las reglas ganan a todas
  las reglas aleatorias con el mismo costo. Pero el costo de entrar y salir
  (0,30% por mes, 3,6% por año) se come casi todo: el alfa neto es 0,5% anual,
  sin significancia, y se vuelve negativo con costos ×2. Agregar las vísperas
  de feriado (C3) suma operaciones que cuestan más de lo que rinden.
- **C2:** iguala el Sharpe de SPY con la mitad del drawdown, pero el efecto no
  es significativo (t 1,28) y noviembre–abril no es la mejor ventana de seis
  meses: queda segunda de 12 (octubre–marzo 0,60; diciembre–mayo 0,57; la peor,
  abril–septiembre, 0,14).

## 3. Diagnósticos

Retorno medio por posición en el mes, desarrollo (pb por sesión): −2: 11,6;
−1: 8,5; **+1: 32,0**; +2: 10,7; +3: 3,5; resto del mes: 1,1. Casi todo el
efecto está en el primer día hábil del mes.

## 4. Qué queda

- Las pruebas acumuladas sobre acciones de EE. UU. y SPY pasan a 73
  (todo el proyecto: 81). La validación 2006–2022 sigue sin usar para reglas
  de calendario.
- Observación no probada (no es una hipótesis registrada): quien ya invierte
  podría hacer sus compras o rebalanceos el anteúltimo día hábil del mes en vez
  de en otra fecha, sin costo adicional. No genera una estrategia autónoma.
- Con este resultado se agotan las ideas de precios previstas con el plan
  actual de EODHD; lo siguiente es señales con balances.
