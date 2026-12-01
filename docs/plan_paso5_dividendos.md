# Paso 5 — Señal de rendimiento por dividendos

Estado: **aprobado por el usuario el 30/11/2026, antes de calcular la señal**.
Se registró antes de mirar ningún resultado de la señal.

## 1. Pregunta

¿Las acciones del universo del paso 2 con mayor rendimiento por dividendos de los
últimos 12 meses rinden más, ajustado por riesgo y neto de costos, que el universo
equiponderado?

Expectativa previa: moderada. El rendimiento por dividendos es una versión débil
de la señal "valor", el valor anduvo mal en 2016–2020 (el período de validación) y
la señal se solapa con baja volatilidad, que ya falló en validación en este mismo
universo.

## 2. Datos (solo plan EODHD EOD All World)

- **Precios:** mismo universo, descarga y limpieza que el paso 2
  (`datos/universo_eodhd.py`, `datos/limpieza.py`, PR 1). La caché del paso 2 no se
  conservó, así que se vuelve a descargar. Control: el universo equiponderado
  2001–2015 debe reproducir el del paso 2 (Sharpe 0,25, CAGR 6,1%) con diferencia
  menor a 0,02 de Sharpe; si no, se frena y se explica antes de seguir.
- **Dividendos:** `/api/div/{CODE}.US` (fecha ex, monto ajustado por splits y monto
  sin ajustar) y `/api/splits/{CODE}.US`, solo para los tickers que pasaron el
  prefiltro de liquidez, con `to` = 2022-12-31. Nada de 2023 en adelante.
- Datos fuera del repo (`data/`, en `.gitignore`).

## 3. Definición de la señal (sin anticipación)

Para cada acción elegible, en la última sesión del mes `t` (la misma en que se mide
la elegibilidad):

    rendimiento_t = Σ D_i × S(ex_i → t) / close_t

- `D_i`: dividendo en efectivo sin ajustar con **fecha ex** en (t − 365 días, t].
  La fecha ex se anuncia antes de que ocurra, así que todo dividendo usado ya era
  conocido en `t`.
- `S(ex_i → t)`: producto de los splits con fecha en (ex_i, t], para expresar el
  monto en acciones de hoy. Solo usa splits ya ocurridos en `t`.
- `close_t`: precio sin ajustar al cierre de `t`.
- Para tickers partidos por la limpieza (`CODE#2`, ...) se usan solo los
  dividendos con fecha ex dentro del tramo.

Reglas de datos, fijas:

1. Se descartan montos ≤ 0 y pagos en moneda distinta de USD.
2. **Dividendos especiales:** un pago se excluye si supera 2 veces la mediana de
   los pagos del mismo ticker con fecha ex en los 24 meses previos (hacen falta al
   menos 2 pagos previos), o si por sí solo es más del 10% del precio de cierre
   anterior a la fecha ex.
3. Rendimiento > 20%: se trata como error de datos o situación de quiebra y la
   acción queda fuera del ranking ese mes (sigue en el universo de referencia).
4. Acciones sin dividendos en 12 meses: rendimiento 0 (no pagadoras). Nunca entran
   en el decil o quintil superior salvo que haya menos pagadoras que el tamaño de
   la cartera, y eso se reporta.

Control de calidad (diagnóstico, no criterio): se compara, por ticker y año, el
dividendo de la API con el implícito en el cociente `adjusted_close / close` de
los precios. Si entre las deslistadas la API cubre menos del 80% de los dividendos
implícitos (contra las activas), se frena y se consulta antes de correr.

## 4. Variantes (las únicas que se prueban)

Misma cronología, costos y reglas que el paso 2: elegibilidad y señal con datos
hasta el cierre del último día del mes, ejecución al cierre del primer día hábil
siguiente, solo largos, equiponderado, 10 pb + 5 pb por lado sobre el turnover,
deslistado −30%.

| ID | Cartera |
|---|---|
| D1 | Decil superior de rendimiento por dividendos (10% de los elegibles) |
| D2 | Quintil superior (20% de los elegibles) |

Sin grilla de parámetros: ventana de 12 meses y umbrales de la sección 3 fijos.

## 5. Particiones

| Segmento | Período | Uso |
|---|---|---|
| Desarrollo | 2001–2015 | D1 y D2 |
| Validación | 2016–2022 | Una sola corrida, solo la variante que pase desarrollo (si pasan las dos, la de mayor Sharpe en desarrollo) |
| Test bloqueado | 2023–2026 | Sin cambios: sigue bloqueado |

**Declaración:** 2016–2022 ya se usó una vez en este mismo universo (validación de
baja volatilidad H2 del paso 2, que no pasó). Lo reutilizamos sabiéndolo; su
valor como muestra independiente es menor y por eso el ajuste por pruebas
múltiples cuenta todo lo anterior.

## 6. Pruebas múltiples

El Sharpe deflactado (Bailey y López de Prado) se calcula con **N = 34 pruebas**:
las 32 combinaciones del paso 2 en este universo más D1 y D2. La varianza entre
Sharpes usa los 34 Sharpes mensuales de desarrollo (los 32 del paso 2 se toman de
`desarrollo.json`, publicado en los archivos del proyecto). Los pasos 3 y 4 usaron
otros activos y no se cuentan en el criterio; se reporta además el resultado con
N = 41 (sumando las 4 variantes del paso 3 y las 3 hipótesis del paso 4) como
sensibilidad.

## 7. Criterios

**Para pasar desarrollo (2001–2015)**, las tres:

1. Sharpe neto mayor que el del universo equiponderado y alfa contra el
   equiponderado con t-HAC ≥ 2.
2. Sharpe por encima del percentil 95 de 200 carteras aleatorias del mismo tamaño.
3. Resultado en la misma dirección con deslistado 0% y −100%.

**Para ser candidata al test bloqueado (validación 2016–2022)**, las cuatro:

1. Sharpe neto mayor que el del universo equiponderado, alfa positivo con
   t-HAC ≥ 2.
2. Por encima del percentil 95 de 1.000 carteras aleatorias.
3. Sharpe deflactado (PSR con N = 34) ≥ 0,95.
4. Turnover y costos reportados; robusto a la regla de deslistado.

Si nada pasa, se documenta como resultado negativo.

## 8. Diagnósticos (se reportan, no deciden)

- SPY Buy & Hold como referencia.
- Solapamiento promedio con el decil de baja volatilidad 252 días (H2 del paso 2)
  y regresión del retorno contra el universo y contra H2 a la vez, para ver si el
  dividendo aporta algo más allá de baja volatilidad.
- Sensibilidad: costos ×2, sin el filtro de especiales, deslistado 0% y −100%.
- Cobertura: cantidad de pagadoras por mes y fracción del universo.

## Registro: control de calidad (01/12/2026, antes de calcular la señal)

Resultado del control de la sección 3: cobertura de la API contra dividendos
implícitos 0,88 en activas y 0,66 en deslistadas (razón 0,75 < 0,80) → **se frenó
y se consultó**, como dice el plan.

Diagnóstico de la diferencia: el 24% de la suma de dividendos implícitos en
deslistadas viene de meses con rendimiento implícito > 20% (en activas, 2%), es
decir, de errores del factor de ajuste de EODHD en deslistadas (p. ej. `WFT~2`),
no de dividendos que falten en la API. Sin esos meses la cobertura es 0,89 en
activas y 0,86 en deslistadas (razón 0,97); la mediana API/implícito entre
pagadoras es 0,95 en ambos grupos y en menos del 0,5% de los meses falta un
dividendo que el ajuste sí muestra.

Decisión del usuario (01/12/2026, antes de calcular la señal): seguir con desarrollo con el plan sin cambios.
