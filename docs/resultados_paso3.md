# Resultados del paso 3 — Volatility targeting sobre SPY

Corrida única del 30/11/2026, con las cuatro variantes registradas en
`docs/plan_paso3_gestion_riesgo.md` (commit anterior a la corrida). Tramos ya
observados en el proyecto: **no es evidencia confirmatoria.** Test 2023+ y
cuarentena sin abrir.

Reproducir: `python scripts/correr_paso3.py SPY_US_eodhd_snapshot_20261016.csv salida/`

## Veredicto

**Ninguna variante es candidata.** El volatility targeting cumple lo que promete
en riesgo (en 2020–2022 casi reduce a la mitad el drawdown, y no solo por tener
menos invertido) pero **no mejora el Sharpe** frente a Buy & Hold, y en
desarrollo lo empeora. Ninguna llega a Sharpe deflactado 0,95.

## Desarrollo 2014–2019

| | CAGR | Vol. | Sharpe | DD máx. | Exp. media | Turnover/año | Costos/año | ΔSharpe vs B&H (IC 90%) | DSR N=4 | DD exp. constante |
|---|---|---|---|---|---|---|---|---|---|---|
| Buy & Hold | 11,9% | 13,1% | 0,70 | −19,4% | 1,00 | 0 | 0 | — | — | — |
| V1 EWMA, tope 1 | 9,9% | 11,4% | 0,63 | −15,2% | 0,93 | 0,7 | 0,11% | −0,07 (−0,17; 0,03) | 0,90 | −18,0% |
| V2 GARCH, tope 1 | 9,1% | 11,3% | 0,57 | −16,8% | 0,91 | 2,8 | 0,42% | −0,13 (−0,23; −0,05) | 0,87 | −17,7% |
| V3 EWMA, tope 1,5 | 9,7% | 14,0% | 0,52 | −18,0% | 1,21 | 2,9 | 1,34% | −0,18 (−0,36; 0,01) | 0,84 | −23,1% |
| V4 GARCH, tope 1,5 | 8,7% | 13,9% | 0,46 | −19,8% | 1,23 | 10,9 | 2,59% | −0,24 (−0,41; −0,07) | 0,81 | −23,5% |

Solo V1 cumple el criterio de drawdown. Ninguna cumple Sharpe ni DSR.

## Validación 2020–2022

| | CAGR | Vol. | Sharpe | DD máx. | Exp. media | Turnover/año | Costos/año | ΔSharpe vs B&H (IC 90%) | DD exp. constante |
|---|---|---|---|---|---|---|---|---|---|
| Buy & Hold | 7,7% | 25,0% | 0,31 | −33,7% | 1,00 | 0 | 0 | — | — |
| V1 EWMA, tope 1 | 5,7% | 14,2% | 0,26 | −18,9% | 0,73 | 1,2 | 0,18% | −0,05 (−0,38; 0,24) | −25,6% |
| V2 GARCH, tope 1 | 7,3% | 14,5% | 0,35 | −18,2% | 0,77 | 7,8 | 1,16% | +0,05 (−0,31; 0,37) | −26,7% |
| V3 EWMA, tope 1,5 | 5,8% | 15,6% | 0,25 | −18,4% | 0,85 | 3,3 | 0,82% | −0,06 (−0,44; 0,29) | −29,4% |
| V4 GARCH, tope 1,5 | 5,7% | 15,9% | 0,24 | −19,5% | 0,90 | 15,9 | 2,77% | −0,06 (−0,49; 0,31) | −30,6% |

Las cuatro cumplen el criterio de drawdown; solo V2 tiene Sharpe ≥ B&H, por un
margen que el bootstrap no distingue de cero (prob. ≤ 0: 0,47).

## Retorno por año

| Año | B&H | V1 | V2 | V3 | V4 |
|---|---|---|---|---|---|
| 2014 | 13,5% | 13,5% | 11,3% | 10,6% | 9,5% |
| 2015 | 1,2% | −1,7% | −0,6% | −6,3% | −8,2% |
| 2016 | 12,0% | 10,1% | 9,3% | 9,2% | 8,9% |
| 2017 | 21,7% | 21,2% | 19,9% | 30,0% | 28,5% |
| 2018 | −4,6% | −4,7% | −6,0% | −5,0% | −6,4% |
| 2019 | 31,2% | 24,1% | 23,6% | 24,4% | 25,4% |
| 2020 | 18,3% | 10,0% | 16,9% | 9,6% | 17,7% |
| 2021 | 28,7% | 25,8% | 22,7% | 26,5% | 18,0% |
| 2022 | −18,0% | −14,5% | −14,0% | −14,6% | −15,0% |

## Lectura

1. **El riesgo baja de verdad.** En validación el drawdown pasa de −34% a −18/−19%
   con cualquier variante, y es 7–12 puntos menor que el de tener la misma
   exposición media fija. Es la primera vez en el proyecto que algo mejora un
   aspecto de forma consistente fuera del tramo de desarrollo.
2. **El retorno por unidad de riesgo no mejora.** Se paga en los rebotes: 2019 y
   la recuperación de 2020 llegan con exposición baja. Es el resultado conocido
   de que el volatility targeting ayuda mucho menos en un solo índice que en
   carteras de factores.
3. **GARCH no aporta sobre EWMA como insumo.** Sus pronósticos se mueven más, la
   banda de 0,10 no alcanza y el turnover se multiplica por 4–5; los costos se
   comen cualquier ventaja de pronóstico.
4. **El apalancamiento (tope 1,5) empeora todo**: financiación y costos de
   2–3% anual.
5. Advertencia de convención: el efectivo no rinde nada pero el Sharpe descuenta
   rf 3%. Eso castiga a las variantes que pasan tiempo fuera. No se cambia
   después de ver los resultados.

## Implicancia

Para un inversor que valora caídas más chicas, V1 (EWMA, sin apalancamiento,
poco turnover) es una regla de **asignación de riesgo** razonable, no una fuente
de ganancia extra. No hay base para tratarla como estrategia que le gane al
mercado.
