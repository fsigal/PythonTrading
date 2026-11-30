# Paso 2 — Resultados en desarrollo (2001–2015)

Corrida del 30/11/2026. Universo: las 1.000 acciones ordinarias de EE. UU. más
líquidas con precio ≥ US$ 5 (incluye deslistadas), rebalanceo mensual, solo largos,
equiponderado, costos 15 pb sobre el turnover, deslistado −30%, rf 3%.
32 combinaciones probadas (`scripts/correr_paso2.py`). Los datos 2016 en adelante
no se usaron.

## Benchmarks

| Cartera | CAGR | Volatilidad | Sharpe | Drawdown máx. |
|---|---|---|---|---|
| SPY Buy & Hold | 5,1% | — | 0,21 | −52,9% |
| Universo equiponderado | 6,1% | 22,3% | 0,25 | −58,0% |

## Mejor combinación de cada hipótesis

| Hipótesis | Parámetros | CAGR | Vol. | Sharpe | DD máx. | Turnover/año | Alfa vs EW | t-HAC | PSR deflactado |
|---|---|---|---|---|---|---|---|---|---|
| H1 Momentum | 12-1, quintil | 6,6% | 21,3% | 0,27 | −60,0% | 6,8 | +1,2% | 0,47 | 0,38 |
| **H2 Baja volatilidad** | **252 días, decil** | **8,6%** | **10,8%** | **0,55** | **−37,4%** | **2,6** | **+4,0%** | **2,26** | **0,75** |
| H3 Momentum ajustado | 12-0, quintil | 7,4% | 18,6% | 0,32 | −57,7% | 6,7 | +2,1% | 0,81 | 0,45 |
| H4 Reversión 1 mes | quintil | 0,4% | 33,5% | 0,09 | −72,9% | 19,0 | −4,7% | −1,84 | 0,15 |

Tabla completa: `data/resultados_paso2/desarrollo.json` (local, no versionado).

## Lectura

- **Momentum (H1, H3) no aporta** en 2001–2015 con costos: alfa cercano a cero en
  todas las variantes. El período incluye el colapso del momentum de 2009.
- **Reversión (H4)** pierde con costos, como se esperaba (turnover 19 veces por año).
- **Baja volatilidad (H2) es la única señal con evidencia**: Sharpe 0,55 contra
  0,25 del universo, mitad de la volatilidad y drawdown 20 puntos menor. Alfa de
  4%/año contra el equiponderado (t = 2,26) y contra SPY (t = 2,84, beta 0,54).
  Gana en los tres quinquenios (8,6 vs 7,0; 4,3 vs 4,0; 13,2 vs 7,3%).
- **Pero no pasa el filtro de pruebas múltiples:** con 32 combinaciones, la
  probabilidad deflactada de Sharpe positivo es 0,75 (el umbral habitual es 0,95).
  Además, baja volatilidad es una anomalía muy conocida y ventana 252 es la más
  larga de la grilla (la señal mejora monótonamente con la ventana).

## Sensibilidad de H2 (252 días, decil)

| Escenario | CAGR H2 | Sharpe H2 | CAGR universo |
|---|---|---|---|
| Deslistado 0% | 9,5% | 0,63 | 7,2% |
| Deslistado −30% (base) | 8,6% | 0,55 | 6,1% |
| Deslistado −100% | 6,6% | 0,37 | 3,7% |
| Costos ×2 (30 pb) | 8,2% | 0,51 | — |

La ventaja sobre el universo se mantiene en los tres supuestos de deslistado.
200 carteras aleatorias del mismo tamaño: Sharpe mediano 0,10, percentil 95 0,18;
H2 queda por encima de todas. (Ojo: las aleatorias rotan todo cada mes y pagan
mucho más costo; la comparación justa es contra el universo equiponderado.)

## Limitaciones

- EODHD no informa el motivo del deslistado (fusión vs quiebra); la regla de −30%
  es una aproximación y mueve bastante el nivel de los resultados.
- Datos ajustados de EODHD con errores frecuentes en deslistadas (ver
  `docs/decisiones.md`); las reglas de limpieza son fijas pero imperfectas.
- Cobertura de deslistadas posiblemente incompleta en 2000–2002.

# Validación 2016–2022 (corrida única, autorizada por el usuario el 30/11/2026)

Solo H2 (baja volatilidad, 252 días, decil), parámetros fijados en desarrollo.

| Cartera | CAGR | Volatilidad | Sharpe | Drawdown máx. |
|---|---|---|---|---|
| SPY Buy & Hold | 11,6% | — | 0,56 | −23,8% |
| Universo equiponderado | 8,1% | 20,4% | 0,34 | −32,0% |
| H2 baja volatilidad | 8,7% | 14,7% | 0,44 | −26,3% |

- Alfa contra el universo: +2,5% anual, **t-HAC = 0,75** (criterio: ≥ 2). **No pasa.**
- Supera a las 1.000 carteras aleatorias (percentil 100), pero esas pagan
  mucho más costo por rotación; no alcanza.
- Queda **por debajo de SPY** en CAGR y en Sharpe.

**Conclusión:** ninguna de las cuatro hipótesis registradas pasa a candidata. H2
reduce la volatilidad y el drawdown, como predice la literatura, pero su ventaja
de retorno ajustado no se sostiene fuera de la muestra de desarrollo con un
margen estadísticamente distinguible. El test bloqueado 2023–2026 no se abre.
