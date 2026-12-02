# Registro de decisiones de la migración a Python

## 2026-11-30 — Primera versión (datos + volatilidad)

### Resultado de la réplica sintética V12.39 / V12.41B

| Parámetro | Simulado | R (documento) | Python |
|---|---|---|---|
| ω | 2,0000e-6 | 1,2472e-6 | 1,2472e-6 |
| α | 0,080000 | 0,069329 | 0,069329 |
| β | 0,900000 | 0,917756 | 0,917755 |
| α + β | 0,980000 | 0,987084 | 0,987084 |
| NLL | — | −5.250,1393 | −5.250,1393 |

Los tres puntos iniciales convergieron (14–17 iteraciones BFGS); la diferencia
máxima de NLL entre ellos fue 4e-11.

### Convenciones adoptadas (a revisar)

1. **Verosimilitud con constante** ½ Σ [log 2π + log h_t + r_t²/h_t]. Es la única
   convención que reproduce −5.250,1393 (sin constante da −6.720,44).
2. **Varianza inicial h_1.** Con la serie sintética se usa h_1 = 1e-4 (valor del
   generador); así se reproduce R. Con varianza muestral los parámetros cambian
   en el quinto decimal. Para datos reales el valor por defecto es la varianza
   muestral (ddof = 0) de la ventana de estimación. **Debe confirmarse cuál usa R
   con datos reales.**
3. **Parametrización**: ω = exp(θ₀), α = s·a, β = s·(1−a) con s, a logísticas.
   Impone α + β < 1 y α, β > 0 en el interior; los bordes α = 0 o β = 0 no se
   alcanzan exactamente (riesgo conocido para la convergencia en fronteras).
4. **Criterio de convergencia**: BFGS de SciPy con `gtol = 1e-8` y máximo 2.500
   iteraciones. SciPy no ofrece la tolerancia relativa sobre la función objetivo
   (`reltol = 1e-11`) del `optim` de R; las tolerancias no son equivalentes.
5. **Puntos iniciales**: (α, β) ∈ {(0,05; 0,90), (0,10; 0,85), (0,03; 0,95)},
   ω fijado para que la varianza incondicional sea h_1. Son elección propia,
   no los de R.
6. **EWMA en C02**: se reinicia en cada día con la varianza muestral de la
   ventana de 1.000 observaciones y recorre esa ventana.
7. **HAC**: Newey-West con núcleo de Bartlett y rezago floor(4 (T/100)^(2/9)),
   valor p unilateral con la normal. Coincide con `statsmodels` sin corrección
   por grados de libertad.

### Gobernanza

- El snapshot EODHD (SHA256 `5264efc0…855c7`, 4.223 filas) solo se lee hasta
  2022-12-31 (3.272 filas). Las 951 filas posteriores no se cargan ni se analizan.
- No se ejecutó C02 sobre datos reales. Correrlo sobre desarrollo/validación es
  exploratorio y requiere decisión explícita.

## 2026-11-30 — Varianza inicial y primera corrida de C02

- Confirmado por el usuario: R usa la varianza muestral de la ventana. Se adopta
  `np.var(..., ddof=1)`, equivalente a `var()` de R (n − 1).
- Corrida **exploratoria** de C02 sobre SPY 2010–2022 autorizada por el usuario
  (`scripts/correr_c02.py`). Pronósticos desde 2013-12-24 (tras la primera
  ventana de 1.000 retornos), 109 reestimaciones GARCH.

| Tramo | T | d̄ (EWMA − GARCH) | t HAC | p unilateral | ¿Rechaza H0 al 5%? |
|---|---|---|---|---|---|
| Total 2013-12 a 2022 | 2.271 | 0,0755 | 2,88 | 0,002 | Sí |
| Desarrollo 2013-12 a 2019 | 1.515 | 0,0895 | 2,62 | 0,004 | Sí |
| Validación 2020–2022 | 756 | 0,0473 | 1,25 | 0,106 | No |

No es evidencia confirmatoria: ambos tramos ya fueron observados en el
proyecto en R. Los bloqueos B01–B06 siguen abiertos.

## 2026-11-30 — Motor de backtesting y métricas

- Módulos `senales` (MAC, Buy & Hold) y `backtest` (motor y métricas). La señal
  de t se aplica al retorno de t+1; el costo (costo + slippage, en pb) se cobra
  sobre el turnover. Retornos simples del precio ajustado, efectivo sin
  rendimiento, 252 sesiones por año.
- Control contra R, Buy & Hold SPY 2015–2022 (V2.2):

| Métrica | R (V2.2) | Python (EODHD) |
|---|---|---|
| CAGR | 10,10% | 10,08% |
| Drawdown máximo | −33,7% | −33,72% |
| Sharpe (rf = 0) | 0,450 | 0,609 |

  CAGR y drawdown coinciden (la diferencia de CAGR puede venir del proveedor:
  V2.2 es anterior a EODHD). El Sharpe no coincide: R probablemente descuenta
  una tasa libre de riesgo o usa otra fórmula. **Pendiente de confirmar.**
- La selección walk-forward de MAC de V2.2 (CAGR 3,61%) todavía no está
  portada: requiere conocer la regla de selección de parámetros.

## 2026-11-30 — Sharpe, costos y walk-forward de V2.2

Fuente: capturas de una revisión del código R (`04_backtest.R`) compartidas por
el usuario. Esto revela detalles del backtesting en R, no de GARCH/EWMA, así
que no afecta la independencia de la línea C02.

Confirmado por esas capturas:
- Retorno de estrategia p_t·r_t − |p_t − p_{t−1}|·(c + s), con c = 0,10% y
  s = 0,05% (15 pb en total) y la señal del día anterior. El motor ya hacía esto.
- Sharpe = √252 · media(r − rf) / desvío muestral(r − rf).
- Walk-forward anual con ventana expansiva, eligiendo la combinación con mayor
  Sharpe de entrenamiento y manteniéndola fija el año siguiente.

**Inferido, sin confirmar en el código R:**
- rf = 3% anual, convertido a diario como (1,03)^(1/252) − 1. Con eso Buy & Hold
  da Sharpe 0,450 y la estrategia OOS 0,113, iguales a R.
- Grilla: rápida ∈ {20, 30, 40, 50, 60}, lenta ∈ {100, 150, 200, 250}. Si se
  agrega rápida = 10, 2021 y 2022 eligen 10/100 y el CAGR baja a 2,96%.
- El Sharpe de entrenamiento excluye el calentamiento de la media lenta.

| Métrica (walk-forward 2015–2022) | R (V2.2) | Python |
|---|---|---|
| CAGR | 3,61% | 3,60% |
| Volatilidad | 14,30% | 14,28% |
| Sharpe | 0,113 | 0,113 |
| Drawdown máximo | −29,1% | −29,11% |
| Selección 2015 / 2016 / 2017 | 40/150, ?/100, 40/100 | 40/150, 40/100, 40/100 |
| Sharpe entrenamiento 2015 / 16 / 17 | 1,180 / 0,818 / 0,641 | 1,182 / 0,818 / 0,641 |
| Sharpe OOS 2015 / 16 / 17 | −1,060 / −0,372 / 2,520 | −1,070 / −0,372 / 2,521 |

Las diferencias restantes son compatibles con el cambio de proveedor de datos
(V2.2 es anterior a EODHD).

## 2026-11-30 — Tasa libre de riesgo confirmada

- El usuario confirmó que R usaba rf = 3% anual constante por defecto. Sigue
  siendo inferida la conversión a diaria, (1,03)^(1/252) − 1, y también la grilla.

## 2026-11-30 — Grilla de V2.2 confirmada

- Rápida ∈ {20, 30, 40, 50, 75, 100}, lenta ∈ {100, 150, 200, 250, 300}, con
  rápida < lenta: 29 combinaciones (solo se excluye 100/100). Confirmada por el usuario.
- Con esta grilla, 2021 elige 100/300 en vez de 40/100. El resultado OOS no
  cambia: CAGR 3,60%, volatilidad 14,28%, Sharpe 0,113, drawdown −29,11%.
- Única convención que sigue siendo inferida: la conversión diaria de rf y la
  exclusión del calentamiento en el Sharpe de entrenamiento.

## 2026-11-30 — Paso 2: motor de sección cruzada (sin datos reales todavía)

- Plan e hipótesis registradas en `docs/plan_paso2_seccion_cruzada.md`.
- Módulo `seccion_cruzada`: rebalanceo al cierre de la primera sesión del mes con
  señal y elegibilidad calculadas hasta la sesión anterior; equiponderado, solo
  largos; costos 15 pb sobre Σ|Δw|.
- Deslistados: retorno hasta el último precio × (1 + retorno de deslistado),
  −30% por defecto (Shumway 1997), sobreescribible por ticker (p. ej. 0 para
  fusiones en efectivo). El valor pasa a efectivo hasta el siguiente rebalanceo.
  **Regla a confirmar y a someter a sensibilidad.**
- La descarga de EODHD nunca pide fechas desde 2023; el `Panel` rechaza fechas
  bloqueadas.
- Probado solo con datos sintéticos (incluye una quiebra y una señal sembrada).

## 2026-11-30 — Descarga de EODHD y limpieza del universo

- Plan del usuario: EOD All World (incluye deslistadas). Descarga del 30/11/2026:
  50.948 acciones ordinarias de EE. UU. (activas y deslistadas), 1999–2022.
  11.434 pasan el prefiltro (alguna vez precio ≥ US$ 5 y volumen en dólares
  mediano de 63 días ≥ US$ 2 M); 33.910 no lo pasan y 5.604 no tienen datos.
  El corte del top 1.000 por liquidez nunca baja de US$ 9 M, así que el
  prefiltro no deja afuera a nadie que pudiera entrar al universo.
- **Cambio respecto del plan:** no se filtra por "NYSE" porque EODHD informa la
  bolsa actual; las empresas que pasaron de la NYSE a OTC antes de deslistarse
  quedarían afuera (sesgo de supervivencia). El universo es "las 1.000 acciones
  ordinarias de EE. UU. más líquidas con precio ≥ US$ 5".
- La calidad del ajustado de EODHD en deslistadas es mala: picos que se
  revierten, factores de ajuste rotos (saltos ×1.000), códigos `_old` que
  mezclan dos empresas. Reglas fijas en `datos/limpieza.py`. Las caídas que el
  precio bruto confirma (Fannie Mae 2008, Bear Stearns 2008, Gulfport 2021) se
  conservan.
- Cobertura de deslistadas posiblemente incompleta en 2000–2002 (pocas bajas en
  la burbuja puntocom): riesgo residual de sesgo de supervivencia al inicio.

## 2026-11-30 — Validación del paso 2

- Validación 2016–2022 de H2 (baja volatilidad 252 d, decil), corrida una vez
  con autorización del usuario. Alfa vs equiponderado 2,5%/año, t = 0,75; por
  debajo de SPY. No pasa. Detalle en `docs/resultados_paso2.md`.
- El segmento 2016–2022 queda **usado** para H2; cualquier variante nueva de baja
  volatilidad ya no tiene validación limpia en este universo.

## 2026-11-30 — Paso 3: volatility targeting sobre SPY

- Hipótesis registradas antes de correr en `docs/plan_paso3_gestion_riesgo.md`
  (cuatro variantes: EWMA/GARCH × tope 1/1,5; objetivo 15%, banda 0,10).
- Corrida única sobre desarrollo 2014–2019 y validación 2020–2022, ambos ya
  observados. **Ninguna variante es candidata**: bajan el drawdown (validación
  −18% vs −34%) pero no mejoran el Sharpe; DSR (N = 4) entre 0,81 y 0,90.
  Detalle en `docs/resultados_paso3.md`.
- Los tramos 2014–2022 quedan **usados** para volatility targeting sobre SPY.
- Test 2023+ y cuarentena sin abrir. Datos posteriores al 16/10/2026 reservados
  como muestra independiente futura.

## 2026-11-30 — Motor diario y paper trading de V1

- Aprobado por el usuario: motor diario de recomendaciones con paper trading de
  la regla V1 (EWMA, tope 1). Plan en `docs/plan_paper_trading.md`.
- Gobernanza: nuevo indicador `paper_trading = ENABLED`. Siguen
  `signal_eligible = False` y `broker_execution = DISABLED`: no hay dinero real
  ni broker.
- **Decisión del usuario sobre el calentamiento:** leer los últimos 100
  retornos anteriores al 17/10/2026 (cierres desde el 26/05/2026, dentro del
  test bloqueado y la cuarentena) solo como insumo de la EWMA, para que el
  pronóstico sea el mismo que en el backtest desde el primer día. No se calcula
  ninguna métrica sobre ese tramo. Alternativa descartada: usar solo datos
  desde el 17/10/2026 (el valor inicial habría pesado 18% al arrancar).
- El módulo `datos.prospectivo` nunca pide fechas anteriores al 26/05/2026 y
  conserva exactamente los 101 cierres previos al 17/10/2026. `cargar_eodhd`
  sigue bloqueando todo desde 2023.
- Registro prospectivo en `registro/paper_trading/recomendaciones.jsonl`
  (cadena de hashes, sin precios de EODHD).

## 2026-11-30 — Replay histórico del motor (prueba de funcionamiento)

- Pedido del usuario: correr el motor día por día sobre datos pasados. Se le
  ofreció arrancar el 2/6/2026 (abriendo jun–sep del test bloqueado) y **eligió
  arrancar el 17/10/2026**, sin abrir nada nuevo del test.
- `scripts/replay_motor.py`: 29 decisiones (19/10 a 27/11/2026), registro propio
  en el directorio de salida, nunca en `registro/paper_trading/`. Es una prueba
  de que el motor funciona, no evidencia prospectiva.
- `datos.prospectivo.INICIOS_AUTORIZADOS` lista los inicios permitidos; hoy solo
  el 17/10/2026.

## 2026-12-01 — Fuente de datos de balances (paso 8)

- Relevamiento del 30/11/2026: EODHD Fundamentals (US$ 59,99/mes, sin precios)
  no tiene balances de empresas deslistadas antes de 2018, lo que mete sesgo de
  supervivencia en el desarrollo 2001–2015. SimFin no documenta deslistadas ni
  fechas de presentación. Sharadar Bundle (US$ 69/mes, historia completa) tiene
  balances desde 1998, deslistadas y dimensión "tal como se presentó" (ARQ/ART)
  indexada a la fecha del 10-Q/10-K.
- Recomendación: Sharadar Bundle. El usuario pausó el 30/11 y retomó el 01/12;
  plan en `docs/plan_paso8_balances.md`, aprobado el 01/12 antes de descargar datos. El usuario contrató Sharadar Bundle.

## 2026-12-01 — Opción 2: cartera final 60/40 + V1

- Tras ~41 pruebas sin ventaja (pasos 2 a 9, muestra 2023–2026 ya usada), el
  usuario eligió asumir que no hay alfa y quedarse con una cartera de bajo costo
  que controla caídas.
- Comparación descriptiva 1998–2022 (`scripts/comparar_opcion2.py`): SPY 7,6%
  anual / caída máx. −55%; SPY + V1 6,4% / −42% (~8 cambios por año); 60/40
  6,6% / −33%; 60/40 + V1 6,1% / −26% (~2 cambios por año). Sharpe 0,31–0,36 en
  todas: no se eligió por Sharpe sino por caída.
- **El usuario eligió 60/40 + V1.** Regla V1 sin cambios aplicada a un índice
  60/40 SPY/IEF de pesos fijos diarios; pesos SPY 0,6·w, IEF 0,4·w, efectivo
  1 − w; rebalanceo cuando cambia w y el primer día hábil de cada mes.
- El calentamiento autorizado el 30/11 (100 retornos previos al 17/10/2026,
  solo insumo de la EWMA) se usa también para IEF.
- Registro nuevo `registro/paper_trading/recomendaciones_6040.jsonl` (regla
  `V1-6040`). El registro de SPY + V1 queda cerrado con su única entrada.
- Paso a dinero real: `docs/plan_produccion_6040.md`.
