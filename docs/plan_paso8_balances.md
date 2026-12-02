# Paso 8 — Señales con datos de balances (valor y rentabilidad)

Estado: **aprobado por el usuario el 01/12/2026, antes de descargar los datos**.
Se registra antes de comprar los datos y de mirar ningún resultado.

## 1. Pregunta

¿Las acciones de EE. UU. baratas respecto de sus ganancias, las más rentables, o
las que combinan ambas cosas rinden más que el universo equiponderado, ajustado por
riesgo y neto de costos?

Expectativa previa: **moderada para rentabilidad y la combinación, baja para valor
solo.** La rentabilidad bruta (Novy-Marx 2013) y su combinación con valor tienen
evidencia fuera de muestra razonable. Valor anduvo mal en 2016–2020, que cae dentro
de nuestro período de validación.

## 2. Datos: Sharadar Bundle, historia completa (licencia personal)

Se eligió Sharadar porque es la única fuente relevada con balances
**point-in-time** y **empresas deslistadas** para todo 2001–2022 (EODHD no tiene
balances de deslistadas antes de 2018; ver `docs/decisiones.md`).

Tablas que se usan (descarga masiva `years=full`, archivos zip en `data/sharadar/`,
fuera del repo):

| Tabla | Uso |
|---|---|
| `tickers` | Universo: acciones ordinarias de EE. UU., activas y deslistadas, `permaticker` como identificador estable, sector |
| `stocks` (SEP) | Precios diarios, volumen, cierre ajustado por dividendos y splits |
| `fundamentals` (SF1) | Balances, **solo dimensiones `ARQ` y `ART`** (tal como se presentaron, sin reexpresiones) |
| `actions` | Motivo del deslistado (fusión o adquisición frente a otros) |
| `daily` | Solo control cruzado de capitalización y EV/EBIT, no entra en la señal |

Reglas de datos, fijas:

1. **Corte duro:** al cargar se descarta todo registro con fecha posterior al
   31/12/2022 (precios por `date`, balances por fecha de presentación). Hay una
   prueba automática que falla si algún dato de 2023+ llega al motor.
2. **Sin anticipación:** un balance se usa en el mes `t` solo si su fecha de
   presentación ante la SEC (`datekey`, del 10-Q/10-K) es **anterior** a la última
   sesión de `t`. Balances con más de 15 meses de antigüedad no se usan.
3. El sector de `tickers` es el actual, no el histórico. Se usa solo para excluir
   financieras y bienes raíces (sección 3), donde el cambio de sector es raro; se
   declara como limitación.

Control de calidad antes de calcular cualquier señal (si falla, se frena y se
consulta):

- El universo equiponderado 2001–2015 armado con Sharadar se compara con el del
  paso 2 (EODHD: Sharpe 0,25, CAGR 6,1%). Diferencia de Sharpe mayor a 0,05 →
  se frena y se explica.
- Cobertura de balances: fracción del universo con EBIT, EV y rentabilidad bruta
  válidos por mes, separada en activas y deslistadas. Si entre deslistadas es menor
  al 80% de la de activas → se frena.
- EV/EBIT propio contra el de la tabla `daily`: correlación de rangos mensual
  reportada; mediana menor a 0,9 → se frena.

## 3. Universo

Igual que el paso 2, pero con precios de Sharadar: acciones ordinarias de EE. UU.
(NYSE, NASDAQ, NYSE MKT), activas y deslistadas; en cada fin de mes, precio ≥ US$ 5,
al menos 252 sesiones de historia y top 1.000 por volumen en dólares mediano de 63
sesiones.

Para las señales de balances se excluyen **financieras y bienes raíces** (EV y
rentabilidad bruta no tienen sentido para bancos y aseguradoras). El universo de
referencia (equiponderado) se calcula igual, sin esa exclusión y también con ella,
y se reportan los dos; el criterio usa el de la misma población (sin financieras).

## 4. Señales (definiciones fijas)

Datos en dólares, balances `ART` (últimos 12 meses) para flujos y `ARQ` (último
trimestre) para saldos.

| ID | Hipótesis | Señal (mayor = mejor) |
|---|---|---|
| B1 | Valor | **EBIT / EV**, con EV = capitalización + deuda − caja. Capitalización = cierre sin ajustar × acciones en circulación del último balance. EV ≤ 0 o EBIT faltante → fuera del ranking |
| B2 | Rentabilidad | **Ganancia bruta / activos totales** (Novy-Marx) |
| B3 | Valor + rentabilidad | Promedio de los rangos percentiles de B1 y B2 |

Variante única por hipótesis: **quintil superior**, equiponderado, solo largos.
Sin grilla de parámetros.

Cronología, costos y reglas iguales a los pasos anteriores: señal con datos hasta
el cierre del último día del mes, ejecución al cierre del primer día hábil
siguiente, 10 pb + 5 pb por lado sobre el turnover. Deslistado: 0% si `actions`
indica fusión o adquisición, −30% en cualquier otro caso (sensibilidad 0% y −100%).

## 5. Particiones

| Segmento | Período | Uso |
|---|---|---|
| Desarrollo | 2001–2015 | B1, B2 y B3 |
| Validación | 2016–2022 | Una sola corrida, solo la variante que pase desarrollo (si pasan varias, la de mayor Sharpe en desarrollo) |
| Test bloqueado | 2023–2026 | Sin cambios: sigue bloqueado |

**Declaración:** 2016–2022 ya se usó una vez en acciones de EE. UU. (baja
volatilidad, paso 2). Se reutiliza sabiéndolo.

## 6. Pruebas múltiples

Sharpe deflactado con **N = 40**: las 37 pruebas previas sobre acciones de EE. UU.
(pasos 2, 5 y 6) más B1, B2 y B3. Sensibilidad con N = 76 (todas las pruebas en
EE. UU., incluido el timing de SPY de los pasos 3 y 7).

## 7. Criterios

**Para pasar desarrollo (2001–2015)**, las tres:

1. Sharpe neto mayor que el del universo equiponderado (sin financieras) y alfa
   contra él con t-HAC ≥ 2.
2. Sharpe por encima del percentil 95 de 200 carteras aleatorias del mismo tamaño.
3. Misma dirección con deslistado 0% y −100% y con costos ×2.

**Para ser candidata al test bloqueado (validación 2016–2022)**, las cuatro:

1. Sharpe neto mayor que el equiponderado, alfa positivo con t-HAC ≥ 2.
2. Por encima del percentil 95 de 1.000 carteras aleatorias.
3. Sharpe deflactado (PSR con N = 40) ≥ 0,95.
4. Turnover y costos reportados; robusto a la regla de deslistado.

Si nada pasa, se documenta como resultado negativo.

## 8. Diagnósticos (se reportan, no deciden)

- SPY Buy & Hold como referencia.
- Regresión contra el equiponderado, baja volatilidad 252 días (H2 del paso 2) y
  momentum 12-1 a la vez, para ver si los balances aportan algo propio.
- Retorno por año y en 2007–2009.
- Cobertura mensual de cada señal y turnover.

## 9. Trabajo y costo

- Suscripción: Sharadar Bundle historia completa, US$ 69/mes. Alcanza con uno o dos
  meses; al cancelar hay que borrar los datos según la licencia.
- Código nuevo: `datos/sharadar.py` (descarga y carga con corte 2022),
  `seccion_cruzada/balances.py` (señales point-in-time), pruebas con datos
  sintéticos y `scripts/correr_paso8.py`. El motor de backtest y la estadística
  del paso 2 se reutilizan.
- La clave va en la variable de entorno `SHARADAR_API_KEY` (o como secreto de red
  en el encabezado `x-api-key` para `api.sharadar.com`); nunca en el repo ni en el chat.
