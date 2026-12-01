# Paso 9 — Ensamble multifactor en la muestra bloqueada 2023–2026

Estado: **aprobado por el usuario el 01/12/2026, antes de leer datos de 2023+.** Se registró antes de
leer ningún dato posterior al 31/12/2022. Mientras no esté aprobado, el código no
abre la muestra bloqueada.

## 1. Pregunta y contexto

Después de 84 pruebas (40 sobre acciones de EE. UU.) sin una estrategia que pase validación, ¿una combinación
fija y sin optimizar de cuatro factores conocidos (valor, rentabilidad, momentum
y baja volatilidad) supera al universo equiponderado y a SPY, neto de costos, en
el único período que nunca miramos: enero de 2023 a noviembre de 2026?

Por qué esta prueba y no otra:

- Los cuatro factores se eligieron por la literatura (Asness, Moskowitz y Pedersen
  2013; Novy-Marx 2013; Frazzini y Pedersen 2014), no por cómo anduvieron acá.
  Que algunos hayan fallado en 2016–2022 no cambia la receta: pesos iguales,
  definiciones ya escritas en los pasos 2 y 8, ningún parámetro nuevo.
- Los períodos de desarrollo y validación ya se usaron. Armar el ensamble mirando
  qué anduvo sería sobreajuste. La muestra 2023–2026 es la única prueba limpia y
  **se usa una sola vez**: no hay segunda corrida ni ajuste posterior.

Expectativa previa: **baja.** Son unos 47 meses, y 2023–2024 fue un período en que
pocas acciones grandes explicaron buena parte de la suba del índice, lo que en
general perjudica a carteras equiponderadas y a valor. Por eso el criterio es
estricto: solo se acepta un resultado muy claro.

## 2. Datos

Sharadar Bundle (las mismas tablas que el paso 8: `tickers`, `stocks`,
`fundamentals`, `actions`; la clave en `SHARADAR_API_KEY`). SPY de EODHD
(`EODHD_API_TOKEN`) como referencia. Archivos fuera del repo, con SHA256 en
`data/sharadar/manifiesto.json`.

Reglas sin cambios respecto del paso 8: balances solo `ARQ`/`ART`, usados si su
fecha de presentación es anterior al corte y tienen menos de 15 meses; capitalización
con acciones en base actual de Sharadar por precio ajustado solo por splits.

Apertura de la muestra bloqueada:

- Hasta que el usuario apruebe este plan, todo sigue cortado al 31/12/2022.
- Con la aprobación, el script del paso 9 (y solo él) carga datos hasta el último
  día disponible (se espera el 30/11/2026) con la opción explícita
  `--abrir-test-bloqueado`. Escribe `test_bloqueado.json` y se niega a correr si
  ese archivo ya existe.
- Los datos de 2021–2022 se usan como historia para las señales de enero de 2023
  (momentum 12 meses, volatilidad 252 sesiones, balances de 2022).

## 3. Universo

Igual que los pasos 2 y 8: acciones ordinarias de EE. UU. (NYSE, NASDAQ, NYSE MKT),
activas y deslistadas; en cada fin de mes precio ≥ US$ 5, al menos 252 sesiones de
historia y top 1.000 por volumen en dólares mediano de 63 sesiones. Se excluyen
**financieras y bienes raíces** (sector actual de Sharadar, limitación ya declarada),
porque EBIT/EV y ganancia bruta/activos no tienen sentido para ellas.

## 4. Señal del ensamble (definición fija)

En cada fin de mes, para cada acción elegible no financiera:

| Factor | Señal (mayor = mejor) | Origen |
|---|---|---|
| Valor | EBIT (12 meses, `ART`) / EV (capitalización + deuda − caja); EV ≤ 0 → sin señal | B1, paso 8 |
| Rentabilidad | Ganancia bruta (`ART`) / activos totales (`ARQ`) | B2, paso 8 |
| Momentum | Retorno de t−12 a t−1 meses (meses de 21 sesiones) | H1, paso 2 |
| Baja volatilidad | − desvío de retornos diarios de 252 sesiones (≥ 90% de datos) | H2, paso 2 |

1. Se calcula el rango percentil de cada factor **entre las acciones elegibles que
   tienen los cuatro factores válidos**.
2. Puntaje = promedio simple de los cuatro rangos (pesos iguales, 1/4 cada uno).
3. Cartera: **quintil superior** del puntaje (unas 160 acciones), equiponderada,
   solo largos. Desempate determinístico por ticker.

Sin grilla, sin variantes, sin filtros adicionales. El quintil se toma de los pasos
anteriores (B1–B3).

## 5. Cronología, costos y deslistados

Iguales a los pasos 2 y 8: señal con datos hasta el cierre de la última sesión del
mes, ejecución al cierre de la primera sesión del mes siguiente; costos 0,10% +
0,05% de slippage por lado sobre el turnover; tasa libre de riesgo 3% anual.
Deslistado: 0% si `actions` indica fusión o adquisición, −30% en otro caso
(sensibilidad 0% y −100%).

Período del test: rebalanceos desde la primera sesión de enero de 2023 hasta la
primera de noviembre de 2026; el último mes cierra en la última sesión disponible.
Unos **47 retornos mensuales**.

## 6. Verificación previa en 2001–2022 (no decide nada)

Para comprobar que el código funciona, el ensamble se corre antes sobre 2001–2022,
**después** de registrar este plan. Ese resultado se reporta como control técnico:
no cambia ninguna definición ni el criterio, y no cuenta como evidencia a favor ni
en contra (los cuatro factores ya se miraron en ese período).

## 7. Pruebas múltiples

Sharpe deflactado con **N = 41**: las 40 pruebas previas sobre acciones de EE. UU.
(pasos 2, 5, 6 y 8) más el ensamble. Varianza de los Sharpes: la de esas 40
pruebas más la del ensamble. Sensibilidad con N = 77 (incluye el timing de SPY de
los pasos 3 y 7).

## 8. Criterio de éxito (las cinco a la vez)

1. Sharpe neto del ensamble **mayor que el del universo equiponderado** sin
   financieras **y mayor que el de SPY**.
2. Alfa contra el equiponderado sin financieras con **t-HAC ≥ 2**.
3. Sharpe por encima del **percentil 95 de 1.000 carteras aleatorias** del mismo
   tamaño, elegidas entre los mismos elegibles.
4. **PSR deflactado (N = 41) ≥ 0,95.**
5. Sigue superando al equiponderado con deslistado 0% y −100% y con costos ×2.

**Si pasa:** queda como candidata, no como estrategia operativa. El siguiente paso
sería sumarla al paper trading 12 meses, sin dinero real, con un plan aparte.

**Si no pasa** (lo esperable): se documenta como resultado negativo y el proyecto
pasa a la opción 2 (regla de volatilidad V1 sobre SPY o 60/40). La muestra
2023–2026 queda usada y ya no sirve como test limpio para nada nuevo.

## 9. Diagnósticos (se reportan, no deciden)

- Cada factor solo (quintil superior) en 2023–2026, para entender qué empujó el
  resultado. No son pruebas nuevas: sus resultados no cambian la decisión.
- Retorno por año (2023, 2024, 2025, 2026 hasta noviembre), drawdown máximo,
  turnover y costo anual.
- Alfa contra SPY y regresión contra el equiponderado, baja volatilidad y momentum.
- Cobertura mensual (acciones con los cuatro factores sobre elegibles no financieras).

## 10. Trabajo

- Código: `seccion_cruzada/ensamble.py` (puntaje por rangos), apertura controlada de
  la carga de Sharadar y del panel, pruebas con datos sintéticos y
  `scripts/correr_paso9.py`.
- El motor de backtest, el universo, las señales y la estadística se reutilizan de
  los pasos 2 y 8 sin cambios.
