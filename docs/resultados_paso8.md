# Paso 8 — Resultados: señales con balances (Sharadar)

Plan: `docs/plan_paso8_balances.md`, aprobado el 01/12/2026 antes de descargar datos.
Datos: Sharadar (tablas `tickers`, `stocks`, `fundamentals`, `actions`, `daily`,
historia completa, descargadas el 01/12/2026; SHA256 en `data/sharadar/manifiesto.json`,
no versionado). Corte duro al 31/12/2022 verificado en cada tabla.
Corridas: `python scripts/correr_paso8.py --calidad`, sin opciones (desarrollo) y
`--validacion B3` (una sola vez).

**Conclusión: B1 (EBIT/EV) y B3 (combinación) pasan desarrollo 2001–2015, las
primeras hipótesis del proyecto que lo logran. B3, la de mayor Sharpe, falla la
validación 2016–2022 en los cuatro criterios: rinde menos que el universo
equiponderado. Resultado negativo; ninguna estrategia de balances queda operativa.**

## 1. Control de calidad

| Control | Resultado | Umbral |
|---|---|---|
| Sharpe del universo equiponderado vs paso 2 (EODHD) | 0,269 vs 0,25 | diferencia ≤ 0,05 |
| Cobertura B1 / B2, acciones activas | 99,7% / 99,9% | |
| Cobertura B1 / B2, acciones luego deslistadas | 98,7% / 99,4% | razón ≥ 0,8 |
| EV/EBIT propio vs tabla `daily` (Spearman mediano, 180 meses) | 0,999 | ≥ 0,9 |
| Capitalización propia vs `daily` (Spearman mediano) | 1,000 | diagnóstico |

La primera corrida frenó: EV/EBIT coincidía solo 0,82. La causa era un error
nuestro, no de los datos: Sharadar expresa las acciones de los balances en la
base de acciones de hoy (reexpresadas por todos los splits posteriores; NVDA
figura con ~21.000 millones de acciones en 2006), y el código las volvía a
corregir por splits. Se corrigió `capitalizacion` (acciones × precio ajustado
solo por splits en la fecha de corte), con su prueba, y el control pasó.
No hay información futura: el producto es la capitalización de esa fecha.
Ninguna hipótesis se había corrido antes de la corrección.

## 2. Desarrollo 2001–2015 (quintil superior, ~162 acciones, sin financieras)

| | B1 EBIT/EV | B2 GP/activos | B3 combinación | EW sin financieras | SPY |
|---|---|---|---|---|---|
| Sharpe neto | 0,46 | 0,36 | **0,50** | 0,27 | 0,21 |
| CAGR neto | 12,1% | 8,7% | 12,4% | 6,8% | 5,1% |
| Volatilidad | 25,2% | 20,9% | 22,8% | 22,8% | 16,8% |
| Drawdown máximo | −64% | −53% | −56% | −55% | −53% |
| Turnover anual / costo anual | 4,2 / 0,6% | 2,3 / 0,3% | 3,5 / 0,5% | 1,7 / 0,2% | |
| Alfa anual vs EW (t-HAC) | 5,2% (**2,13**) | 2,1% (1,40) | 5,6% (**2,69**) | | |
| Percentil entre 200 carteras aleatorias | 100 | 100 | 100 | | |
| Sharpe con deslistado 0% / −100% / costos ×2 | 0,46 / 0,46 / 0,44 | 0,37 / 0,36 / 0,35 | 0,50 / 0,50 / 0,48 | 0,27 / 0,27 / 0,26 | |
| Alfa con EW + baja vol. + momentum (t) | 3,8% (1,79) | 1,6% (1,11) | 4,6% (2,47) | | |
| Retorno 2007–2009 | −8% | −4% | −1% | | |
| PSR deflactado N = 40 / 76 (diagnóstico) | 0,58 / 0,51 | 0,43 / 0,36 | 0,64 / 0,57 | | |
| **Pasa desarrollo** | **Sí** | No (t < 2) | **Sí** | | |

Según el plan, si pasan varias se valida solo la de mayor Sharpe en desarrollo: B3.
Aun en desarrollo el PSR deflactado (0,64) estaba lejos de 0,95.

## 3. Validación 2016–2022 de B3 (corrida única)

| | B3 | EW sin financieras | SPY | Baja vol. (decil) |
|---|---|---|---|---|
| Sharpe neto | 0,33 | 0,41 | 0,56 | 0,66 |
| CAGR neto | 7,9% | 9,8% | 11,6% | 11,7% |
| Volatilidad | 21,5% | 21,6% | 17,2% | 14,0% |
| Drawdown máximo | −35% | −32% | −24% | −21% |
| Turnover anual / costo anual | 2,9 / 0,4% | 1,6 | | |
| Alfa anual vs EW (t-HAC) | −1,3% (−0,60) | | | |
| Alfa anual vs SPY (t-HAC) | −4,1% (−1,60) | | | |
| Percentil entre 1.000 carteras aleatorias | 82 | | | |
| Sharpe con deslistado 0% / −100% / costos ×2 | 0,32 / 0,32 / 0,30 | 0,41 / 0,40 / 0,40 | | |
| PSR deflactado N = 40 / 76 | 0,42 / 0,37 | | | |

| Criterio de validación | Resultado |
|---|---|
| Sharpe > EW y alfa con t-HAC ≥ 2 | No |
| Sobre el percentil 95 de 1.000 aleatorias | No (82) |
| PSR deflactado (N = 40) ≥ 0,95 | No (0,42) |
| Robusto a deslistado y costos (sobre el EW) | No |

Por año, B3 quedó debajo del EW en 5 de 7 años (2016 a 2020; la mayor brecha
fue 2020: 11% vs 25%) y arriba en 2021 (29% vs 21%) y 2022 (−17% vs −19%).

## 4. Lectura

- El efecto valor/calidad existió en 2001–2015 con datos point-in-time y
  deslistadas incluidas, y fue robusto a costos y deslistado. En 2016–2022
  desapareció, en línea con la debilidad del factor valor publicada para esa
  década. Con este resultado no hay base para operar B1 ni B3.
- El período 2016–2022 queda usado dos veces en acciones de EE. UU. (pasos 2 y 8).
  Pruebas acumuladas: 40 en acciones de EE. UU., 76 en EE. UU. con timing de SPY,
  84 en total.
- La validación no se repite (el script lo impide si existe `validacion.json`).
