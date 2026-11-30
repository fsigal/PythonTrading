# Resultados del paso 4 — Rotación entre clases de activos

Corrido el 30/11/2026 con el plan registrado en
`docs/plan_paso4_rotacion_activos.md`, sin cambios después de ver resultados.
Datos EODHD hasta 2022-12-30; nada desde 2023 se descargó ni se leyó.

## Veredicto

**Ninguna hipótesis es candidata.** H2 y H3 pasan los tres criterios en
desarrollo, pero ninguna le gana en Sharpe al 60/40 en validación.

| Hipótesis | Desarrollo | Validación | Candidata |
|---|---|---|---|
| H1 Dual momentum | No (DSR 0,92) | No (Sharpe y drawdown) | No |
| H2 Tendencia 10 meses | Sí | No (Sharpe) | No |
| H3 Top 3 momentum | Sí | No (Sharpe) | No |

## Desarrollo, 1997-06 a 2012 (3.922 sesiones)

| Cartera | CAGR | Vol. | Sharpe | Drawdown máx. | Turnover anual |
|---|---|---|---|---|---|
| SPY | 5,2% | 21,4% | 0,20 | −55,2% | 0,1 |
| 60/40 | 6,3% | 12,0% | 0,33 | −32,6% | 0,3 |
| Igual peso fijo | 7,5% | 14,6% | 0,37 | −45,9% | 0,5 |
| H1 | 10,3% | 15,3% | 0,52 | −25,3% | 2,4 |
| H2 | 9,3% | 8,6% | 0,73 | −13,1% | 3,0 |
| H3 | 12,2% | 12,7% | 0,74 | −20,6% | 4,6 |

Sharpe deflactado (N = 3 / N = 73): H1 0,92 / 0,61; H2 0,99 / 0,87; H3 0,99 / 0,87.
Diferencia de Sharpe contra el 60/40 (IC 90% bootstrap): H2 +0,41 [+0,01; +0,79],
H3 +0,41 [−0,02; +0,83], H1 +0,20 [−0,17; +0,56].

## Validación, 2013–2022 (2.518 sesiones)

| Cartera | CAGR | Vol. | Sharpe | Drawdown máx. | Turnover anual |
|---|---|---|---|---|---|
| SPY | 12,5% | 17,4% | 0,59 | −33,7% | 0,0 |
| 60/40 | 7,9% | 10,0% | 0,51 | −21,3% | 0,2 |
| Igual peso fijo | 3,6% | 11,5% | 0,10 | −25,3% | 0,3 |
| H1 | 4,6% | 15,8% | 0,18 | −33,7% | 3,8 |
| H2 | 2,9% | 6,3% | 0,02 | −9,9% | 3,8 |
| H3 | 6,7% | 11,5% | 0,37 | −23,2% | 4,6 |

Diferencia de Sharpe contra el 60/40 (IC 90%): H1 −0,33 [−0,58; −0,08],
H2 −0,49 [−0,95; −0,09], H3 −0,14 [−0,58; +0,26].

## Lectura

1. **El desarrollo replica la literatura** (Faber 2007, Antonacci 2014): en
   2000–02 y 2008 las reglas salen de acciones a tiempo (2008: H1 +4,8%, H2
   +0,1%, H3 −3,2% contra SPY −36,8%). Pero ese período es justamente la
   muestra en la que se publicaron y popularizaron estas reglas, así que es
   en buena parte la muestra de sus autores.
2. **En 2013–2022 la diversificación misma dejó de pagar.** La cartera de igual
   peso fijo tuvo Sharpe 0,10: emergentes, materias primas, oro e inmuebles
   rindieron muy por debajo de SPY. Las reglas mejoran a su propio universo
   (H3 0,37 contra 0,10; H2 baja el drawdown a −9,9%), pero no alcanzan a una
   cartera concentrada en EE. UU. como el 60/40.
3. **H1 sufrió el clásico "whipsaw"**: en 2015–16, 2018 y 2020 salió de
   acciones tarde y volvió tarde. En 2022 tampoco protegió (−24,3%) porque el
   refugio (IEF) cayó junto con las acciones.
4. H2 es la más defensiva (drawdown −9,9% a −13,1% en ambos tramos) pero en
   validación rindió casi lo mismo que la tasa libre de riesgo.

## Qué queda usado

Las reglas de rotación entre estas clases de activos quedan probadas en
1997–2022. El test 2023-01-01 a 2026-09-29 y la cuarentena siguen sin abrir.
Probar variantes (otros activos, otros horizontes) sobre los mismos datos
sumaría pruebas y riesgo de sobreajuste; debería registrarse como un paso nuevo.

Archivos: `resultados.json`, `series.csv` (valor de cada cartera) y
`pesos_mensuales.csv` en `/mnt/project-files/resultados/paso4_rotacion_1997_2022/`.
