# Paso 2 — Señales de sección cruzada en acciones de la NYSE

Estado: **propuesta**, pendiente de aprobación de la fuente de datos (30/11/2026).

## 1. Por qué cambiar de enfoque

Sobre SPY ninguna regla de *timing* (MAC, momentum, reversión, ML) superó a
Buy & Hold fuera de muestra. Con un universo amplio la pregunta cambia: ya no es
*cuándo* estar invertido sino *en qué acciones*. Las anomalías de sección cruzada
(momentum, baja volatilidad, reversión) tienen evidencia académica larga, pero
también se sabe que se debilitaron tras su publicación y que los costos se comen
buena parte. El objetivo es medir si sobreviven con nuestros costos y nuestra
disciplina de validación.

## 2. Fuente de datos

| Fuente | Costo | Deslistadas | Notas |
|---|---|---|---|
| **EODHD** (la que ya usás) | Incluido en cualquier plan pago (EOD All-World US$ 19,99/mes) | Sí, 26.000+ tickers de EE. UU., mayormente desde enero 2000 | Lista de símbolos con `delisted=1` y campo de bolsa (NYSE). Sin capitalización histórica salvo plan Fundamentals (US$ 59,99/mes). Licencia personal. |
| Norgate Platinum | US$ 630/año | Sí, desde 1990, con composición histórica de índices | Su software (NDU) es de Windows; no corre en la nube. |
| Sharadar (Nasdaq Data Link) | Sin precio publicado; licencia personal | Sí, 20.000+ empresas | Buena calidad, pero hay que cotizar. |
| CRSP (WRDS) | Solo acceso académico | Sí, el estándar | Incluye retornos de deslistado. |

**Recomendación: EODHD con tu plan actual**, sin gasto adicional. Riesgos conocidos
que el pipeline va a medir y documentar:

- **Retorno de deslistado.** EODHD da el último precio cotizado, no el valor que
  recibió el accionista (quiebra ≈ −100%, fusión ≈ prima en efectivo). Se aplicará
  una regla conservadora fija (p. ej. −30% si el deslistado no es por fusión, a la
  Shumway 1997) y se reportará la sensibilidad.
- **Tickers reutilizados** y cambios de símbolo: se controla con fechas de
  primera/última cotización.
- **Cobertura antes de 2000** escasa, por eso el análisis empieza en 2001.

Para operar necesito: (a) que confirmes qué plan EODHD tenés, (b) que agregues
`eodhd.com` a los dominios permitidos del entorno de nube y (c) que cargues tu API
key como secreto del entorno con el nombre `EODHD_API_TOKEN`. Los datos
descargados quedan fuera del repo (caché local en parquet, en `.gitignore`).

## 3. Universo

- Acciones ordinarias listadas en la NYSE (excluye ETF, fondos, preferidas,
  warrants, ADR opcional), activas **y deslistadas**.
- Elegibilidad mensual, calculada solo con información disponible a esa fecha:
  precio ≥ US$ 5, volumen en dólares mediano de 63 sesiones dentro del top 1.000
  del universo, al menos 252 sesiones de historia.
- El tamaño se aproxima con volumen en dólares (no hace falta capitalización).

## 4. Particiones

| Segmento | Período | Uso |
|---|---|---|
| Desarrollo | 2001–2015 | Diseño y elección de parámetros |
| Validación | 2016–2022 | Una sola evaluación por hipótesis registrada |
| Test bloqueado | 2023–2026 | Sin cambios: sigue bloqueado (B04) |

El desarrollo arranca en 2001 (no en 2010 como SPY) porque la sección cruzada
necesita más ciclos y la cobertura de deslistadas empieza en 2000.

## 5. Hipótesis (registradas antes de mirar los datos)

Todas con rebalanceo mensual, señal con datos hasta el cierre del último día del
mes y ejecución al cierre del primer día hábil siguiente, costos 10 pb + 5 pb de
slippage por lado sobre el turnover, cartera equiponderada del decil (o quintil)
superior, solo largos.

| ID | Hipótesis | Señal | Parámetros a explorar en desarrollo |
|---|---|---|---|
| H1 | Momentum 12-1 | Retorno de t−12 a t−1 meses | Ventana {6, 9, 12}, salto {0, 1}, decil vs quintil |
| H2 | Baja volatilidad | Volatilidad de 252 días (menor = mejor) | Ventana {63, 126, 252} |
| H3 | Momentum ajustado por riesgo | H1 / volatilidad | Igual que H1 |
| H4 | Reversión de corto plazo | Retorno del último mes (menor = mejor) | Solo como control: se espera que los costos la anulen |

Benchmarks: (1) Buy & Hold SPY, (2) universo equiponderado con el mismo
rebalanceo y costos, (3) carteras aleatorias del mismo tamaño (distribución
nula de 1.000 sorteos).

## 6. Criterio de éxito (en validación)

Una hipótesis pasa a candidata para el test bloqueado solo si, en 2016–2022:

1. Sharpe neto mayor que el del universo equiponderado, con alfa positivo y
   t-HAC ≥ 2 en la regresión contra el universo equiponderado.
2. Supera al percentil 95 de las carteras aleatorias.
3. Sharpe deflactado (Bailey y López de Prado) > 0 considerando todas las
   combinaciones probadas en desarrollo.
4. Turnover anual y costos reportados; resultado robusto a la regla de deslistado.

Si nada pasa, se documenta como resultado negativo, igual que con SPY.

## 7. Entregables

- `datos/universo.py`: descarga, caché y armado del universo con deslistadas.
- `seccion_cruzada/`: señales, formación de carteras y backtest mensual con costos.
- `scripts/correr_paso2.py`: corrida de desarrollo y luego de validación.
- Pruebas con un universo sintético (incluye empresas que quiebran) para verificar
  que no hay sesgo de anticipación ni de supervivencia.
