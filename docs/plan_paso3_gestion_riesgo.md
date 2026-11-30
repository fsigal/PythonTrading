# Paso 3 — Gestión de riesgo sobre SPY (volatility targeting)

Estado: **registrado el 30/11/2026, antes de correr ninguna estrategia.**

## 1. Pregunta

Ninguna señal de retorno le ganó a Buy & Hold. La pregunta ahora no es *cuándo
comprar* sino *cuánto tener invertido*: ajustar la exposición a SPY según la
volatilidad pronosticada (EWMA o GARCH) para que el riesgo sea más parejo.

La literatura (Moreira y Muir 2017; Harvey et al. 2018) encuentra que en renta
variable esto baja las colas y los drawdowns y mejora algo el Sharpe, porque la
volatilidad es persistente y los retornos no suben en proporción a ella.

## 2. Datos y declaración de uso previo

- Snapshot SPY de EODHD (SHA256 `5264efc0…855c7`), leído solo hasta 2022-12-31.
- Pronósticos de volatilidad de C02: ventana móvil de 1.000 retornos,
  GARCH(1,1) reestimado cada 21 sesiones, EWMA λ = 0,94. Disponibles desde
  2013-12-24.
- **Desarrollo efectivo: 2014-01-02 a 2019-12-31. Validación: 2020–2022.**
- **Ambos tramos ya fueron observados** en este proyecto (MAC, C02, en R y en
  Python). Esto no es evidencia confirmatoria; es la mejor evaluación posible
  sin abrir datos nuevos.
- El test 2023-01-01 a 2026-09-29 y la cuarentena siguen **bloqueados**.
- Los datos posteriores al 16/10/2026 nunca se usaron. Quedan reservados como
  muestra independiente futura (paper trading o evaluación cuando haya varios
  meses acumulados). No se descargan en este paso.

## 3. Regla

Al cierre del día t, con la varianza pronosticada para t+1 (que usa retornos
hasta t):

    σ̂ = √(252 · h_{t+1})
    w* = min(tope, σ_objetivo / σ̂)
    w_t = w* si |w* − w_{t−1}| > banda, si no w_{t−1}

- σ_objetivo = **15% anual** (volatilidad histórica aproximada de SPY, fijada a
  priori, no estimada con la muestra).
- banda = **0,10** de exposición (para no pagar costos por cambios chicos).
- La exposición w_t gana el retorno de t+1. Costos 0,10% + slippage 0,05% sobre
  |Δw|. Efectivo sin rendimiento (convención del motor). Si w > 1, la parte
  apalancada paga financiación rf + 0,5% = 3,5% anual.
- Sharpe con rf = 3% anual, como en todo el proyecto.

## 4. Variantes (cuatro, ni una más)

| Id | Pronóstico | Tope |
|---|---|---|
| V1 | EWMA | 1,0 (sin apalancamiento) |
| V2 | GARCH | 1,0 |
| V3 | EWMA | 1,5 |
| V4 | GARCH | 1,5 |

Nada de esto se ajusta después de ver resultados. Si se agregan variantes, se
registran aquí con fecha y cuentan como pruebas adicionales en el Sharpe
deflactado.

## 5. Controles

- **Buy & Hold** SPY.
- **Exposición constante equivalente**: SPY con exposición fija igual a la
  exposición media de la variante en ese tramo (calculada ex post, solo como
  vara de medir). Separa el valor del *timing* de volatilidad del simple hecho
  de tener menos invertido.

## 6. Criterios de éxito (cada uno en desarrollo; luego en validación)

1. **Drawdown**: drawdown máximo al menos 20% menor (en términos relativos) que
   el de Buy & Hold **y** menor que el de la exposición constante equivalente.
2. **Sharpe**: Sharpe ≥ Sharpe de Buy & Hold. Se reporta el intervalo de
   bootstrap por bloques (circular, bloques de 20 sesiones, 5.000 réplicas) de
   la diferencia.
3. **Sharpe deflactado** (Bailey y López de Prado 2014) ≥ 0,95 con N = 4. Como
   sensibilidad se informa con N = 70 (aprox. todas las pruebas del proyecto:
   29 MAC, 32 de sección cruzada, 4 aquí y otras).

Una variante es **candidata** solo si cumple 1–3 en desarrollo **y** 1–2 en
validación. Ser candidata no la autoriza a operar: la evaluación independiente
real sería sobre datos posteriores al 16/10/2026 o el test bloqueado, y ambos
requieren decisión explícita del usuario.

## 7. Pregunta secundaria

¿GARCH aporta sobre EWMA como insumo? Se compara V2 contra V1 (y V4 contra V3)
en Sharpe y drawdown. No es criterio de éxito.
