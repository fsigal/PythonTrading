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
