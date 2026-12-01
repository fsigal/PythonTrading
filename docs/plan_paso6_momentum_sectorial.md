# Paso 6 — Momentum por sector e industria

Estado: **aprobado por el usuario el 01/12/2026 ("tal como está"), antes de calcular ninguna
señal ni retorno de estrategia. Lo único que se miró de los datos es la calidad
de los sustitutos (sección 2.1), sin ninguna regla de inversión.

## 1. Pregunta

El momentum de acciones individuales no tuvo alfa en el paso 2. La literatura
dice que buena parte del momentum es de **industria** (Moskowitz y Grinblatt,
1999): las industrias que subieron en los últimos 6–12 meses siguen subiendo el
mes siguiente, y a diferencia de las acciones, el último mes no revierte.
¿Comprar los sectores o industrias con mejor retorno reciente rinde más,
ajustado por riesgo y neto de costos, que tener todos los sectores por igual?

Expectativa previa: baja a moderada. Es una anomalía muy publicada desde 1999 y
con ETFs sectoriales se arbitra barato; los trabajos posteriores encuentran que
se debilitó. Pero es la forma más directa de probar si el momentum sobrevive
cuando se diversifica el riesgo de cada acción.

## 2. Datos (solo plan EODHD EOD All World)

**La clasificación sectorial histórica de cada acción no está disponible**: el
endpoint de fundamentals de EODHD responde *Forbidden* con este plan, y el
entorno no llega a SEC EDGAR ni a la biblioteca de Kenneth French. Por eso el
paso tiene dos partes que no la necesitan:

- **Parte A, sectores:** fondos sectoriales, que ya son carteras sin sesgo de
  supervivencia (el fondo incluye a las empresas que después quebraron).
- **Parte B, industrias de acciones:** industrias **estadísticas**, armadas cada
  mes agrupando acciones por correlación de retornos pasados (sección 4.2). Usan
  solo precios, solo datos anteriores a la decisión y el universo del paso 2 con
  deslistadas, así que tampoco tienen sesgo de supervivencia ni de clasificación
  retrospectiva.

### 2.1 Parte A: nueve sectores SPDR, con sustitutos antes de 1999

Los Select Sector SPDR empiezan el 22/12/1998. Antes se usan fondos Fidelity
Select (precio ajustado por distribuciones, ya netos de sus gastos) y se empalma
por retornos como en el paso 4. Calidad en el solapamiento 1999–2022 (mensual):

| Sector | ETF | Sustituto (desde) | Corr. | Error de seguimiento | Dif. CAGR ETF − sustituto |
|---|---|---|---|---|---|
| Materiales | XLB | FSDPX (1987-04) | 0,95 | 6,9% | −1,7% |
| Energía | XLE | FSENX (1985) | 0,98 | 6,1% | −0,4% |
| Financiero | XLF | FIDSX (1985) | 0,97 | 5,5% | −0,6% |
| Industria | XLI | FSCGX (1986-09) | 0,92 | 8,0% | −0,8% |
| Tecnología | XLK | FSPTX (1985) | 0,93 | 10,7% | −2,4% |
| Consumo básico | XLP | FDFAX (1986-05) | 0,89 | 6,0% | −1,3% |
| Servicios públicos | XLU | FSUTX (1985) | 0,77 | 10,4% | +0,7% |
| Salud | XLV | FSPHX (1985) | 0,76 | 10,3% | −1,4% |
| Consumo discrecional | XLY | FSRPX (1986-06) | 0,92 | 7,5% | −2,0% |

Control de datos de los fondos (antes de calcular señales): los precios ajustados
de los Fidelity Select tienen, en algunas distribuciones de fin de año antes de
1999, una caída de 8–15% seguida de un rebote igual en las 1–3 sesiones
siguientes (el ajuste de EODHD se aplica un día tarde). Ningún par cae sobre un
fin de mes, así que no cambia retornos mensuales ni señales; sí infla la
volatilidad diaria. Por eso **todas las métricas que deciden se calculan con
retornos mensuales** (meses calendario), no diarios. No se corrige nada a mano.

Los sustitutos siguen peor que en el paso 4 (son fondos activos, no índices),
sobre todo salud y servicios públicos. Es una limitación declarada: en el
desarrollo los "sectores" son carteras gestionadas parecidas a los sectores, no
los índices. Comunicaciones (XLC, 2018) e inmuebles (XLRE, 2015) quedan fuera
por falta de historia. Se descartan los fondos con fechas desde 2023.

### 2.2 Parte B: universo de acciones del paso 2

Top 1.000 acciones ordinarias de EE. UU. por liquidez, precio ≥ US$ 5, con
deslistadas, misma descarga y limpieza que el paso 2 (`datos/universo_eodhd.py`,
`datos/limpieza.py`). La caché no se conservó: se vuelve a descargar (≈ 51.000
llamadas, dentro del límite diario). Control: el universo equiponderado
2001–2015 debe reproducir el del paso 2 (Sharpe 0,25, CAGR 6,1%) con diferencia
menor a 0,02 de Sharpe; si no, se frena y se consulta.

## 3. Muestras

| Parte | Desarrollo | Validación | Bloqueado |
|---|---|---|---|
| A, sectores | 1988-05 a 2005-12 | 2006-01 a 2022-12 | 2023 en adelante |
| B, industrias | 2001–2015 | 2016–2022 | 2023 en adelante |

El universo A está completo desde 1987-04 y la primera señal de 12 meses sale a
fin de abril de 1988.

**Declaraciones de uso previo:**
- 2013–2022 ya se usó en el paso 4 para rotar entre clases de activos con ETFs
  (SPY entre ellos). Ninguna regla sobre sectores se probó antes, pero esa parte
  de la validación A no es virgen para el mercado de EE. UU.
- 2016–2022 en el universo de acciones ya se usó una vez (baja volatilidad,
  paso 2). Si B llega a validación, sería el segundo uso.

## 4. Hipótesis (tres, ni una más)

Mecánica común: decisión con datos hasta el cierre del último día hábil del mes,
ejecución al cierre del primer día hábil siguiente, solo largos,
equiponderado, mantener un mes. Costos 0,10% + slippage 0,05% por lado sobre el
turnover. rf 3% anual.

### 4.1 Parte A

| Id | Regla |
|---|---|
| S1 Momentum sectorial 12-1 | Retorno de cada sector de t−12 a t−1 meses (salta el último mes). Se compran los 3 mejores de 9, un tercio cada uno. |
| S2 Momentum sectorial 6 meses | Retorno de los últimos 6 meses, incluido el último (horizonte de Moskowitz y Grinblatt). Los 3 mejores de 9. |

### 4.2 Parte B

| Id | Regla |
|---|---|
| I1 Momentum de industrias estadísticas | Cada fin de mes: (1) para las acciones elegibles con al menos 200 retornos en las 252 sesiones previas, retorno residual = retorno − promedio equiponderado del universo; (2) correlación entre residuales y agrupamiento jerárquico de Ward con distancia √(2(1−ρ)), cortado en **20 industrias**; (3) retorno de cada industria = promedio de los retornos de 6 meses de sus acciones; (4) se compran todas las acciones elegibles de las **4 mejores industrias** (20%), equiponderadas. |

Sin grilla: 20 industrias, 6 meses y 4 industrias son los valores de Moskowitz y
Grinblatt y quedan fijos.

## 5. Controles

- Parte A: **los 9 sectores igual peso**, rebalanceo mensual (vara principal);
  SPY; carteras aleatorias de 3 sectores elegidos al azar cada mes.
- Parte B: **universo equiponderado** (vara principal); SPY; carteras aleatorias
  del mismo tamaño que I1 cada mes.

## 6. Pruebas múltiples

El Sharpe deflactado usa **N = 37**: las 34 pruebas previas sobre acciones de
EE. UU. (paso 2 y paso 5) más S1, S2 e I1, porque los sectores son agregados de
las mismas acciones. Sensibilidad con todas las pruebas del proyecto.

## 7. Criterios

**Para pasar desarrollo**, las tres:

1. Sharpe neto mayor que el del control principal y alfa contra él con
   t-HAC ≥ 2.
2. Sharpe por encima del percentil 95 de 200 carteras aleatorias.
3. Parte A: mismo resultado sin el sector con peor sustituto (salud) y con
   costos ×2. Parte B: misma dirección con deslistado 0% y −100%.

**Validación:** una sola corrida por parte. En A, solo la variante que pase
desarrollo (si pasan las dos, la de mayor Sharpe). Para ser **candidata al test
bloqueado**, las cuatro:

1. Sharpe neto mayor que el del control principal y alfa con t-HAC ≥ 2.
2. Por encima del percentil 95 de 1.000 carteras aleatorias.
3. Sharpe deflactado (N = 37) ≥ 0,95.
4. Turnover y costos reportados; robusta a la sensibilidad del criterio 3 de
   desarrollo.

Ser candidata no autoriza a operar. Si nada pasa, se documenta como resultado
negativo.

## 8. Diagnósticos (se reportan, no deciden)

- Drawdown máximo y CAGR contra SPY y el control.
- Parte A: sectores elegidos por año y turnover.
- Parte B: solapamiento con el decil de momentum 12-1 de acciones (H1 del paso
  2) y regresión contra el universo y H1 a la vez, para ver si el momentum de
  industria aporta algo más allá del de acciones; tamaño promedio de las
  industrias y su correspondencia descriptiva con los 9 sectores SPDR.

## 9. Costo

Parte A: 18 llamadas a la API. Parte B: ≈ 51.000 llamadas (un día de cuota) y
algunas horas de cómputo. Nada de 2023 en adelante se descarga.
