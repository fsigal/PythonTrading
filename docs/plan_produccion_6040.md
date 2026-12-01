# Plan de paso a dinero real — cartera 60/40 + V1

Estado: **borrador del 01/12/2026.** Nada se opera con dinero real hasta que el
usuario apruebe la fase 2 por escrito. `broker_execution` sigue `DISABLED`: las
órdenes las carga el usuario a mano.

## Qué es la cartera

- 60% SPY y 40% IEF (bonos del Tesoro de EE. UU. a 7–10 años) en la parte de
  riesgo; el resto en efectivo o un fondo de liquidez.
- La regla V1 achica la parte de riesgo cuando la volatilidad pronosticada del
  60/40 supera 15% anual: w = mín(1; 15% / σ). Solo cambia si se mueve más de
  10 puntos.
- Se opera solo cuando el reporte diario dice COMPRAR, VENDER o REBALANCEAR
  (esto último el primer día hábil de cada mes). En la historia 1998–2022 fueron
  ~2 cambios de w por año más el rebalanceo mensual.
- Expectativa honesta: no le gana al mercado. Rindió ~6% anual en 1998–2022 con
  una caída máxima de −26% (SPY: 7,6% y −55%). Puede quedar muy por detrás de
  SPY durante años, como en 2013–2021.

## Fase 1 — Paper trading (desde el 01/12/2026, 1 a 3 meses)

El motor diario corre L–V 19:17 de Nueva York (21:17 de Córdoba) y deja el
reporte en `/mnt/project-files/resultados/paper_trading/`.

Criterios para pasar a la fase 2 (todos):
1. Al menos 20 sesiones hábiles seguidas con la recomendación registrada a
   tiempo, o los días faltantes explicados (feriado, EODHD sin cierre) y sin
   recomendaciones inválidas.
2. Al menos un rebalanceo mensual y, si ocurre, un cambio de w registrados y
   revisados a mano contra los precios del día (pesos y acción correctos).
3. Ningún error del motor sin resolver (cadena de hashes íntegra, datos de SPY e
   IEF con las mismas fechas).
4. El usuario hizo al menos una vez el "simulacro de orden": con los pesos del
   reporte y un capital ficticio calculó cuántas cuotas comprar de cada activo.

El resultado (ganancia o pérdida) del paper trading **no** es criterio: 1–3
meses no dicen nada sobre la regla. Solo se verifica que el proceso funcione.

## Fase 2 — Capital chico (3 a 6 meses)

- Monto: uno que el usuario esté dispuesto a ver caer 30% sin cambiar de plan.
- Instrumentos: elegir con un contador antes de empezar. Opciones para un
  residente argentino: ETFs de EE. UU. (SPY/IEF, o VOO/IVV, más baratos; retención
  de 30% sobre dividendos y riesgo de impuesto a la herencia de EE. UU. por
  encima de US$ 60.000), ETFs UCITS irlandeses (CSPX / IBTM o similar, 15% de
  retención, acumulan dividendos) o CEDEARs en BYMA (operar en pesos, spread y
  tipo de cambio). Si se cambia de instrumento, el reporte sigue valiendo: los
  pesos se aplican igual.
- Operativa: después del reporte de las 21:17, cargar órdenes para la apertura
  siguiente (el backtest supone el cierre del día; la diferencia es un costo más).
- Llevar una planilla con cada orden: fecha, precio, comisión, peso resultante.
  Comparar una vez por mes con la cartera simulada; una diferencia de más de
  1 punto en el mes se investiga.
- Para minimizar impuestos y comisiones, se puede rebalancear solo cuando un
  peso se aleja más de 5 puntos del objetivo en vez de todos los meses. Es una
  regla distinta y se decide antes de empezar la fase 2, no después.

## Fase 3 — Capital completo

Después de la fase 2 sin errores de ejecución. Se puede entrar de a partes
(por ejemplo un tercio por mes). La primera evaluación formal de la regla es a
los 12 meses del inicio del registro (diciembre de 2027), con los criterios de
`docs/plan_paper_trading.md`.

## Cuándo parar

- El motor falla dos días hábiles seguidos sin explicación: no operar hasta
  arreglarlo (la cartera queda como está, que es la decisión segura).
- Una caída mayor a −30% (más que la peor histórica de −26%): revisar, pero no
  vender por pánico; la regla ya habrá reducido la exposición.
- Cualquier cambio de regla, objetivo, banda o activos empieza un registro nuevo.
