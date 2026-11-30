# Paso 4 — Rotación y tendencia entre clases de activos

Estado: **registrado el 30/11/2026 (aprobado por el usuario), antes de correr ninguna estrategia.** Queda
registrado cuando el usuario lo aprueba; desde ahí no se cambia.

## 1. Pregunta

Las señales sobre acciones individuales (paso 2) y la gestión de exposición
sobre SPY (paso 3) no le ganaron a Buy & Hold en Sharpe. Una acción o un índice
solo no tienen a dónde ir en una crisis. ¿Rotar entre clases de activos
(acciones EE. UU., internacionales, emergentes, bonos, inmuebles, oro, materias
primas) según momentum y tendencia mejora el Sharpe y el drawdown frente a una
cartera 60/40 y a una cartera diversificada fija?

Literatura: Faber (2007), Antonacci (2014), Moskowitz, Ooi y Pedersen (2012),
Hurst, Ooi y Pedersen (2017).

## 2. Universo y datos

Solo EODHD (plan EOD All World), precio ajustado por dividendos y
distribuciones. Antes del inicio de cada ETF se usa un fondo o índice sustituto
y se empalma por retornos. Los datos no se suben al repositorio.

| Clase | ETF | Sustituto antes del ETF | Desde | Corr. mensual en solapamiento | Error de seguimiento |
|---|---|---|---|---|---|
| Acciones EE. UU. | SPY | — | 1993 | — | — |
| Desarrollados ex EE. UU. | EFA (2001-08) | VGTSX (Vanguard Total Intl) | 1996-05 | 0,987 | 2,8% |
| Emergentes | EEM (2003-04) | VEIEX (Vanguard Emerging) | 1994-06 | 0,985 | 3,7% |
| Tesoro 7–10 años | IEF (2002-07) | VFITX (Vanguard Interm. Treasury) | 1991-12 | 0,982 | 2,3% |
| Tesoro corto (refugio) | SHY (2002-07) | VFISX (Vanguard Short Treasury) | 1991-12 | 0,957 | 0,5% |
| Inmuebles (REIT) | VNQ (2004-09) | VGSIX (Vanguard REIT Index) | 1996-05 | 1,000 | 0,7% |
| Oro | GLD (2004-11) | XAUUSD spot − 0,40% anual | 1990 | 0,999 | 0,8% |
| Materias primas | GSG (2006-07) | S&P GSCI Total Return − 0,75% anual | 1990 | 0,995 | 2,3% |

Los fondos sustitutos ya descuentan sus gastos; al oro spot y al índice GSCI se
les resta el gasto del ETF. Se eligió GSG y no DBC porque replica el mismo
índice que el sustituto (DBC vs GSCI: error de seguimiento 7,5%).

## 3. Muestras

Con 12 meses de historia para la primera señal, el universo completo existe
desde 1997-05.

- **Desarrollo: 1997-06-01 a 2012-12-31** (incluye 2000–02 y 2008).
- **Validación: 2013-01-01 a 2022-12-31** (incluye 2020 y 2022).
- Test 2023-01-01 a 2026-09-29 y cuarentena: **bloqueados**. Nada se descarga
  desde 2023.
- Declaración de uso previo: SPY 2010–2022 ya se usó para medias móviles,
  volatilidad y vol targeting, y el panel de acciones 2001–2022 para el paso 2.
  Ninguna regla de rotación entre clases se probó antes, pero la validación
  2013–2022 no es una muestra virgen para SPY.

## 4. Mecánica común

- Decisión al cierre del último día hábil de cada mes con precios mensuales
  hasta ese día; la nueva cartera gana desde el día hábil siguiente.
- Retornos diarios para las métricas. Entre rebalanceos los pesos derivan.
- Costos 0,10% + slippage 0,05% sobre el turnover. rf 3% anual en el Sharpe.
- El refugio es SHY (Tesoro corto), no efectivo sin rendimiento.

## 5. Hipótesis (tres, ni una más)

| Id | Regla |
|---|---|
| H1 Dual momentum | Retorno 12 meses de SPY y EFA. Si el mayor supera al de SHY, 100% en ese; si no, 100% en IEF. |
| H2 Tendencia por activo | 1/7 en cada uno de SPY, EFA, EEM, IEF, VNQ, GLD, GSG. Cada séptimo se mantiene si el precio supera su media de 10 meses; si no, va a SHY. |
| H3 Momentum relativo + absoluto | Puntaje = promedio de retornos 1, 3, 6 y 12 meses de los 7 activos. Top 3 con 1/3 cada uno; un elegido cuyo retorno 12 meses no supera al de SHY cede su tercio a SHY. |

## 6. Controles

- **SPY Buy & Hold.**
- **60/40**: 60% SPY, 40% IEF, rebalanceo mensual (vara principal).
- **Igual peso fijo**: 1/7 en los 7 activos, rebalanceo mensual. Separa el
  valor del *timing* del simple hecho de diversificar.

## 7. Criterios de éxito

Una hipótesis es **candidata** si cumple 1–3 en desarrollo y 1–2 en validación:

1. **Sharpe** ≥ Sharpe del 60/40 **y** ≥ Sharpe de igual peso fijo. Se reporta
   el intervalo bootstrap por bloques (20 sesiones, 5.000 réplicas) de la
   diferencia contra el 60/40.
2. **Drawdown** máximo al menos 30% menor (relativo) que el de SPY.
3. **Sharpe deflactado** ≥ 0,95 con N = 3. Sensibilidad con N = 73 (todas las
   pruebas del proyecto).

Ser candidata no autoriza a operar: la evaluación independiente sería el test
bloqueado o datos nuevos, con decisión explícita del usuario.
