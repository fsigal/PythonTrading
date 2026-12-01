# Paso 9 — Resultados: ensamble multifactor en la muestra bloqueada 2023–2026

Plan: `docs/plan_paso9_ensamble.md`, aprobado por el usuario el 01/12/2026 antes de
leer datos de 2023 en adelante (commit `2d288df`; el SHA256 del plan,
`fbc5d57e…1672`, queda guardado en `test_bloqueado.json`).
Datos: Sharadar (`tickers`, `stocks`, `fundamentals`, `actions`, descargados el
01/12/2026) y SPY de EODHD.
Corridas: `python scripts/correr_paso9.py --verificacion` (2001–2022, control
técnico) y `--abrir-test-bloqueado` (una sola vez; el script se niega a repetirla).

**Conclusión: el ensamble no pasa. En 2023–2026 rindió igual que el universo
equiponderado (Sharpe 0,77 vs 0,76) y bastante menos que SPY (1,29). Cumple 1 de
los 5 criterios. Resultado negativo: el proyecto pasa a la opción 2 (regla de
volatilidad V1 sobre SPY o 60/40). La muestra 2023–2026 queda usada.**

## 1. Verificación técnica 2001–2022 (no decide)

El código funciona: el 99,4% de los elegibles no financieros tiene los cuatro
factores, la cartera tiene ~161 acciones y el turnover es 4,5 veces por año.

| | Ensamble | EW sin financieras | SPY |
|---|---|---|---|
| Sharpe neto | 0,49 | 0,31 | 0,32 |
| CAGR neto | 9,9% | 7,7% | 7,1% |
| Volatilidad | 16,0% | 22,4% | 16,9% |
| Drawdown máximo | −46% | −55% | −53% |
| Alfa vs EW (t-HAC) | 3,3% (2,43) | | |
| PSR deflactado N = 41 | 0,63 | | |

Estos números mezclan períodos en los que los cuatro factores ya se habían mirado;
no son evidencia, solo confirman que el ensamble se arma bien.

## 2. Test bloqueado: enero 2023 a noviembre 2026 (47 meses, corrida única)

| | Ensamble | EW sin financieras | SPY |
|---|---|---|---|
| Sharpe neto | 0,77 | 0,76 | **1,29** |
| CAGR neto | 13,0% | 14,5% | 19,6% |
| Volatilidad | 13,3% | 15,4% | 12,3% |
| Drawdown máximo | −8,9% | −13,7% | −7,1% |
| Turnover anual / costo anual | 4,5 / 0,7% | | |
| Alfa anual vs EW (t-HAC) | 1,7% (0,54) | | |
| Alfa anual vs SPY (t-HAC) | −1,3% (−0,31) | | |
| Percentil entre 1.000 carteras aleatorias | 98,4 (p95 = 0,73) | | |
| Sharpe con deslistado 0% / −100% / costos ×2 | 0,77 / 0,77 / 0,72 | 0,77 / 0,76 / 0,75 | |
| PSR deflactado N = 41 / 77 | 0,74 / 0,71 | | |

Retorno por año:

| | 2023 | 2024 | 2025 | 2026 (a nov.) |
|---|---|---|---|---|
| Ensamble | 18,9% | 14,7% | 5,0% | 12,9% |
| EW sin financieras | 21,3% | 11,5% | 14,5% | 9,6% |
| SPY | 26,0% | 25,3% | 18,2% | 8,1% |

| Criterio (plan, sección 8) | Resultado |
|---|---|
| 1. Sharpe mayor que EW y que SPY | No (0,77 vs 0,76 y 1,29) |
| 2. Alfa vs EW con t-HAC ≥ 2 | No (0,54) |
| 3. Sobre el percentil 95 de 1.000 aleatorias | Sí (98,4) |
| 4. PSR deflactado N = 41 ≥ 0,95 | No (0,74) |
| 5. Supera al EW con deslistado 0%, −100% y costos ×2 | No (con costos ×2: 0,72 vs 0,75) |

Las carteras aleatorias se rearman cada mes, así que pagan mucho más turnover que
el EW: por eso su mediana (0,58) queda debajo del EW y el ensamble las supera sin
superar al universo.

## 3. Diagnósticos (no deciden)

| Factor solo (quintil) | Sharpe | CAGR | t alfa vs EW |
|---|---|---|---|
| Valor (EBIT/EV) | 0,79 | 16,2% | 0,68 |
| Rentabilidad | 0,75 | 14,9% | 0,15 |
| Momentum 12-1 | 0,63 | 16,2% | 0,29 |
| Baja volatilidad | 0,47 | 8,1% | 0,10 |

- Regresión contra EW, baja volatilidad y momentum: alfa 1,3% anual, t 0,60. Beta
  contra el EW 0,67: el ensamble es una versión algo más defensiva del universo.
- Las 19 acciones deslistadas en cartera salieron por fusión o adquisición; por eso
  el Sharpe no cambia con la regla de deslistado.
- Ningún factor solo se acercó a t = 2 contra el EW.

## 4. Lectura

- Ensamblar cuatro factores bajó la volatilidad y el drawdown respecto del universo,
  pero no agregó retorno ajustado por riesgo. En 2023–2026 la referencia difícil
  fue SPY: rindió 5 puntos por año más que el universo equiponderado (pesaron
  las acciones más grandes), y el ensamble no se le acercó.
- Con esto se cierra la búsqueda con precios y balances: 41 pruebas sobre acciones
  de EE. UU., 85 en total, y ninguna pasó una muestra fuera de muestra.
- La muestra 2023–2026 ya no sirve como test limpio. Cualquier idea nueva tendría
  que probarse en forma prospectiva (paper trading) o con datos nuevos.
