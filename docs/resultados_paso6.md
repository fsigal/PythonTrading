# Paso 6 — Resultados: momentum por sector e industria (desarrollo)

Corrida del 01/12/2026 con el plan aprobado (`docs/plan_paso6_momentum_sectorial.md`),
sin cambios. Mensual, solo largos, 10 pb + 5 pb por lado, rf 3%, métricas con
retornos mensuales.

**Resultado: ninguna de las tres hipótesis pasa desarrollo. No se corrió ninguna
validación** (2006–2022 para sectores y 2016–2022 para acciones quedan sin tocar
para estas señales). 2023 en adelante sigue bloqueado.

## Parte A — Sectores (1988-05 a 2005-12, 212 meses)

| Cartera | CAGR | Vol. | Sharpe | DD máx. | Turnover/año | Alfa vs igual peso | t-HAC | Pctl. aleatorias |
|---|---|---|---|---|---|---|---|---|
| SPY (VFINX antes de 1993) | 11,4% | 14,1% | 0,63 | −44,7% | — | — | — | — |
| 9 sectores igual peso | 13,1% | 13,7% | 0,75 | −31,1% | — | — | — | — |
| Aleatorias 3 sectores (p50 / p95) | | | 0,53 / 0,68 | | | | | |
| **S1 momentum 12-1, top 3** | 16,6% | 14,9% | 0,91 | −30,0% | 4,8 | +3,8% | **2,35** | 100% |
| **S2 momentum 6 meses, top 3** | 14,3% | 15,2% | 0,77 | −26,8% | 6,1 | +1,5% | 1,02 | 99% |

Robustez (criterio 3: el criterio 1 se tiene que seguir cumpliendo):

| | S1 Sharpe (control) | S1 t | S2 Sharpe (control) | S2 t |
|---|---|---|---|---|
| Sin salud (8 sectores) | 0,83 (0,71) | 1,93 | 0,63 (0,71) | −0,09 |
| Costos ×2 | 0,86 (0,75) | 1,91 | 0,71 (0,75) | 0,42 |

- **S1** cumple los criterios 1 y 2 pero **falla el 3 por poco**: sacando salud
  (el sector con peor sustituto) o duplicando costos, el alfa sigue en +3% anual
  pero el t queda en 1,9. Por regla no pasa. La ventaja viene sobre todo de
  1999–2005 (Sharpe 0,39 contra 0,22 del igual peso), justo cuando los sectores
  son los ETFs reales; en 1988–1998 la diferencia es menor (1,29 contra 1,13).
- **S2** no tiene alfa significativo.

## Parte B — Industrias estadísticas (2001–2015, 180 meses)

Control de reproducción: el universo equiponderado da Sharpe 0,246 (paso 2: 0,25). OK.

| Cartera | CAGR | Vol. | Sharpe | DD máx. | Turnover/año | Alfa vs EW | t-HAC | Pctl. aleatorias |
|---|---|---|---|---|---|---|---|---|
| Universo equiponderado | 6,1% | 22,3% | 0,25 | −58,0% | 1,6 | — | — | — |
| Momentum acciones 12-1 decil (paso 2) | 5,7% | 24,2% | 0,23 | −64,9% | 7,8 | — | — | — |
| **I1 top 4 de 20 industrias, 6 meses** | 2,0% | 21,2% | 0,06 | −59,7% | 14,0 | −2,9% | −1,05 | 1% |

Con deslistado 0% y −100% también queda debajo del control (Sharpe 0,11 contra
0,29 y −0,05 contra 0,14). I1 no pasa ningún criterio.

Diagnósticos: I1 compra ~190 acciones por mes; las industrias tienen una mediana
de 37 acciones (la mayor ~157, la menor ~7). Regresado contra el universo y el
momentum de acciones a la vez, I1 carga 0,61 en momentum de acciones (t 6,9) y su
alfa es −3% anual (t −1,7): es momentum de acciones más concentrado y con el
doble de rotación, no una señal distinta. Las industrias estadísticas se parecen
a sectores reales (en dic-2014, energía se agrupa con corr. 0,93 contra XLE,
servicios públicos 0,97 contra XLU, financieras 0,82 contra XLF).

## Lectura

- El momentum de industria en acciones no funcionó 2001–2015 en este universo,
  igual que el de acciones del paso 2.
- El momentum entre sectores grandes (S1) es lo más prometedor que dio el proyecto
  en acciones: alfa de ~3–4% anual, consistente en sensibilidades, pero sin
  llegar a la vara de t ≥ 2 en todas. Con 37 pruebas acumuladas, un t de 1,9–2,3
  en una de ellas es justo lo que se espera por azar con cierta frecuencia.
- No se corre la validación de S1. Probarla ahora sería cambiar la regla después
  de ver el resultado. Si el usuario lo quisiera, debería registrarse como un
  desvío explícito y contar como prueba adicional.

## Pruebas acumuladas

En acciones de EE. UU. (incluidos sectores): 34 previas + 3 = **37**.

Archivos: `/mnt/project-files/resultados/paso6_momentum_sectorial/`
(`desarrollo_sectores.json`, `desarrollo_industrias.json`, series mensuales).
