# Paper trading prospectivo de la regla V1

Estado: **registrado el 30/11/2026, antes de la primera recomendación.**

## 1. Qué se evalúa

La regla V1 del paso 3 (`docs/plan_paso3_gestion_riesgo.md`), sin cambios:
volatility targeting 15% anual sobre SPY con EWMA λ = 0,94, tope 1 (sin
apalancamiento) y banda 0,10. En el paso 3 bajó el drawdown pero no mejoró el
Sharpe y no fue candidata; esta evaluación es una muestra independiente real,
no una autorización para operar.

## 2. Datos

- Muestra prospectiva: sesiones desde el 17/10/2026, descargadas de EODHD por
  `trading_research.datos.prospectivo`.
- Calentamiento del pronóstico (autorizado por el usuario el 30/11/2026): los
  100 retornos anteriores al 17/10/2026 (del 26/05/2026 en adelante), que caen
  en el test bloqueado y la cuarentena. Se usan **solo como insumo** de la
  EWMA. Ninguna métrica se calcula sobre ellos. El resto del test 2023–2026
  sigue sin leerse.
- Ventana EWMA: esos 100 retornos más toda la muestra prospectiva (hasta 1.000),
  inicializada con su varianza muestral, como en C02.

## 3. Prerregistro

- Cada día hábil, después del cierre, `scripts/motor_diario.py` calcula la
  exposición para la sesión siguiente y la agrega a
  `registro/paper_trading/recomendaciones.jsonl`: solo agregado, cada línea con
  el hash de la anterior y la huella SHA256 de los precios usados (no los
  precios). El commit en GitHub es la marca de tiempo externa.
- Una recomendación cuenta solo si se registró antes de las 09:30 de Nueva York
  de la sesión siguiente. Si un día no se registra, la cartera mantiene la
  posición anterior (no se rellena después).
- Cambiar la regla, el objetivo, la banda o los costos invalida la serie: una
  regla nueva empieza un registro nuevo desde cero.

## 4. Simulación

Convenciones del motor de backtesting: la exposición decidida al cierre de t
gana el retorno de t+1 (supuesto optimista: en la práctica la orden saldría al
cierre de t o a la apertura de t+1), costos 0,10% + slippage 0,05% sobre |Δw|,
efectivo sin rendimiento. Buy & Hold entra el mismo día con el mismo costo.

## 5. Evaluación

- Los reportes intermedios son descriptivos. No se saca ninguna conclusión
  antes de 12 meses de registro (primera evaluación: un año después de la
  primera recomendación válida).
- Criterios en esa evaluación, iguales a los del paso 3: drawdown máximo al
  menos 20% menor que el de Buy & Hold y Sharpe (rf 3%) mayor o igual que el de
  Buy & Hold, con el intervalo de bootstrap por bloques de la diferencia.
- Con un año de datos la potencia es baja: un resultado favorable se reporta
  como "consistente con", no como confirmación.
