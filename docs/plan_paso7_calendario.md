# Paso 7 — Efectos de calendario sobre el índice S&P 500

Estado: **aprobado por el usuario el 01/12/2026 ("Sí, aprobalo"), antes de correr.** No se calculó ninguna
regla ni retorno por fecha del calendario. Lo único que se miró de los datos es
su disponibilidad y calidad (sección 2).

## 1. Pregunta

¿Estar invertido en el S&P 500 solo en ciertas fechas del calendario (cambio de
mes, víspera de feriados, noviembre–abril) rinde más, ajustado por riesgo y neto
de costos, que tenerlo todo el tiempo?

Es la última alternativa con el plan actual de EODHD antes de pasar a señales con
balances. Expectativa previa: **baja**. Son de las anomalías más publicadas
(Ariel 1987, Lakonishok y Smidt 1988, Ariel 1990, Bouman y Jacobsen 2002). El
efecto de cambio de mes es el que mejor sobrevivió en la literatura posterior
(McConnell y Xu 2008), pero entrar y salir cada mes cuesta 0,30% ida y vuelta,
del mismo orden que el efecto.

## 2. Datos (solo plan EODHD EOD All World, 5 llamadas ya hechas)

| Serie | Desde | Uso |
|---|---|---|
| `SP500TR.INDX` (S&P 500 con dividendos) | 1988-01-04 | Activo de las reglas hasta el 28/01/1993, menos el gasto de SPY (0,0945% anual) |
| `SPY.US` ajustado | 1993-01-29 | Activo de las reglas desde su inicio |
| `GSPC.INDX` (S&P 500 sin dividendos) | 1927-12-30 | Solo réplica descriptiva 1928–1987 (sección 7) |

Controles de calidad hechos (sin calcular ninguna regla):
- `VFINX` (fondo índice de Vanguard, desde 1980) **se descarta**: su precio
  ajustado no descuenta las distribuciones de ganancias de capital de fin de año
  (caídas de 1–7% a fines de diciembre que no están en el índice), justo en la
  ventana del cambio de año.
- `GSPC.INDX` no tiene sábados (la bolsa operó sábados hasta 1952) y en 1968
  tiene los miércoles cerrados por la crisis administrativa. No tiene
  dividendos, así que solo sirve para comparar días entre sí, no contra comprar
  y mantener.
- Todo se pide con `to=2022-12-31`; nada de 2023 en adelante se descarga ni se lee.

## 3. Muestras

| | Período | Uso previo |
|---|---|---|
| Réplica descriptiva | 1928–1987 (índice sin dividendos) | Es la muestra donde la literatura descubrió los efectos; no decide nada |
| **Desarrollo** | 1988-01 a 2005-12 | Ninguno en el proyecto. Es posterior a la publicación del cambio de mes y de feriados; para noviembre–abril, buena parte es anterior a 2002 |
| **Validación** | 2006-01 a 2022-12 | SPY 2010–2022 ya se usó (C02, volatility targeting 2014–2022, rotación 2013–2022). Ninguna regla de calendario se probó nunca |
| Bloqueado | 2023 en adelante | Sin tocar |

## 4. Hipótesis (tres, ni una más)

Mecánica común: decisión con el calendario de feriados **regulares** de la NYSE
(se publica con anticipación; los cierres imprevistos, como el 11/9/2001 o el
huracán Sandy, no se anticipan), ejecución al cierre. Fuera de la ventana, en
efectivo al 3% anual. Costo 0,10% + slippage 0,05% por cada entrada o salida.
Sin apalancamiento ni posiciones cortas. Parámetros fijos de la literatura, sin
grilla.

| Id | Regla | Exposición aprox. | Operaciones por año |
|---|---|---|---|
| **C1 Cambio de mes** | Invertido durante la última sesión del mes y las tres primeras del siguiente (ventana −1 a +3 de Lakonishok y Smidt). Compra al cierre de la anteúltima sesión, venta al cierre de la tercera. | 19% | 24 |
| **C2 Noviembre–abril** ("sell in May") | Invertido del cierre de la última sesión de octubre al cierre de la última de abril. | 50% | 2 |
| **C3 Cambio de mes + vísperas de feriado** | C1 más la sesión anterior a cada feriado regular (Ariel 1990). Si las ventanas se tocan, se mantiene la posición sin operar. | 22% | ≈ 36 |

## 5. Controles

- **Vara principal: SPY comprar y mantener** (con la historia del índice antes de 1993).
- C1 y C3: 1.000 reglas aleatorias con la misma cantidad de sesiones por mes en
  bloques de igual largo, ubicadas al azar dentro del mes (mismo costo).
- C2: las otras 11 ventanas de seis meses corridos (se reportan; con 18 ciclos no
  alcanzan para un percentil 95, así que no deciden).

## 6. Pruebas múltiples

Sharpe deflactado con **N = 73**: 37 pruebas sobre acciones de EE. UU. (pasos 2,
5 y 6) + 29 combinaciones de MAC y 4 de volatility targeting sobre SPY + estas 3.
Sensibilidad con todas las pruebas del proyecto (N = 81).

## 7. Criterios

**Para pasar desarrollo**, las tres:

1. **Efecto:** en la regresión diaria del retorno en exceso del índice contra una
   variable que vale 1 en la ventana, coeficiente positivo con t-HAC ≥ 2.
2. **Estrategia:** Sharpe neto mayor que el de SPY y alfa contra SPY con
   t-HAC ≥ 2. C1 y C3, además, por encima del percentil 95 de las reglas aleatorias.
3. **Robustez:** se mantiene la dirección y t ≥ 1,5 con costos ×2 y sacando el año
   de mayor aporte.

**Validación:** una sola corrida, solo de las reglas que pasen desarrollo (si
pasan C1 y C3, solo la de mayor Sharpe, porque comparten casi toda la ventana).
Para ser **candidata al test bloqueado**: criterios 1 y 2 en 2006–2022 y Sharpe
deflactado (N = 73) ≥ 0,95. Ser candidata no autoriza a operar. Si nada pasa, se
documenta como resultado negativo y se cierra la línea de precios con este plan.

## 8. Diagnósticos (se reportan, no deciden)

- Réplica 1928–1987 en el índice sin dividendos: retorno medio por posición del
  día en el mes (−5 a +5), víspera de feriado contra resto, noviembre–abril contra
  mayo–octubre. Sirve para verificar que el código reproduce lo publicado.
- Retorno medio por día del mes y por mes del año en desarrollo.
- Exposición, operaciones, costo anual, drawdown máximo y CAGR contra SPY.
- Combinación con la regla V1 de paper trading: no se evalúa en este paso.

## 9. Costo

5 llamadas a la API (ya hechas) y minutos de cómputo.
