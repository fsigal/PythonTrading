# Paso 5 — Resultados: rendimiento por dividendos (desarrollo 2001–2015)

Corrida del 01/12/2026 con el plan aprobado (`docs/plan_paso5_dividendos.md`), sin
cambios. Universo y motor del paso 2: top 1.000 acciones de EE. UU. por liquidez con
deslistadas, mensual, solo largos, equiponderado, 15 pb, deslistado −30%, rf 3%.

**Resultado: ninguna variante pasa desarrollo. La validación 2016–2022 no se corrió**
(queda sin tocar para esta señal).

## Control de reproducción

El universo equiponderado reproduce el paso 2 (Sharpe 0,246, CAGR 6,1%) y la baja
volatilidad 252 días decil también (Sharpe 0,549).

## Resultados

| Cartera | CAGR | Vol. | Sharpe | DD máx. | Turnover/año | Alfa vs EW | t-HAC | Pctl. aleatorias | PSR deflactado (N=34) |
|---|---|---|---|---|---|---|---|---|---|
| SPY Buy & Hold | 5,1% | 16,8% | 0,21 | −52,9% | — | — | — | — | — |
| Universo equiponderado | 6,1% | 22,3% | 0,25 | −58,0% | 1,6 | — | — | — | — |
| Baja volatilidad (paso 2) | 8,6% | 10,8% | 0,55 | −37,4% | 2,6 | — | — | — | — |
| **D1 decil dividendos** | 8,4% | 21,6% | 0,35 | −63,7% | 3,2 | +3,0% | 1,13 | 100% | 0,62 |
| **D2 quintil dividendos** | 8,8% | 19,8% | 0,38 | −59,9% | 2,5 | +3,2% | 1,57 | 100% | 0,66 |

Criterios de desarrollo: (1) Sharpe > EW con t-HAC ≥ 2 → **no** en ambas;
(2) > p95 de 200 aleatorias → sí; (3) robusto al deslistado → sí. Falla el (1).

## Lectura

- Las carteras de alto dividendo rindieron más que el universo (unos 3 puntos por
  año), pero con mucho ruido: t = 1,1 y 1,6, lejos de 2. Con 34 pruebas en este
  universo, la probabilidad deflactada de Sharpe positivo es 0,62–0,66.
- **No aporta nada más allá de baja volatilidad.** En una regresión contra el
  universo y la cartera de baja volatilidad a la vez, el alfa desaparece (−0,7% y
  −0,1% anual, t ≈ 0) y la carga en baja volatilidad es fuerte (t ≈ 6). El
  solapamiento de acciones es solo 28–30%, pero el retorno se explica por el mismo
  factor. Y baja volatilidad ya falló en validación 2016–2022.
- Las carteras aleatorias superadas no dicen mucho: rotan todo cada mes y pagan más
  costos; la comparación que importa es contra el equiponderado.

## Sensibilidad (Sharpe)

| Escenario | D1 | D2 | Universo |
|---|---|---|---|
| Base (deslistado −30%) | 0,35 | 0,38 | 0,25 |
| Deslistado 0% | 0,36 | 0,39 | 0,29 |
| Deslistado −100% | 0,32 | 0,35 | 0,14 |
| Costos ×2 | 0,32 | 0,36 | — |
| Sin filtro de especiales | 0,39 | 0,40 | — |
| PSR deflactado con N = 41 | 0,61 | 0,65 | — |

## Datos

- 3.543 códigos con dividendos y splits de EODHD; 60.669 pagos en el panel, 2.015
  marcados como especiales y 969 casos con rendimiento > 20% fuera del ranking.
- En promedio 562 pagadoras por mes (56% de los elegibles); nunca hubo que completar
  la cartera con no pagadoras.
- Control de calidad: ver el registro al final del plan (alarma explicada por
  errores del ajuste de EODHD en deslistadas; el usuario decidió seguir).

Resultados completos: `data/resultados_paso5/` (local) y
`/mnt/project-files/resultados/paso5_dividendos/`.
