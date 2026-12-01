# Registro prospectivo de paper trading

`recomendaciones_6040.jsonl` (cartera 60/40 + V1, desde el 01/12/2026) y
`recomendaciones.jsonl` (V1 sobre SPY, cerrado) los escribe solo `scripts/motor_diario.py`, una línea por
sesión, después del cierre y antes de la apertura siguiente. **No editar a
mano**: cada línea guarda el hash de la anterior y `leer_registro` falla si
algo cambia. Contiene valores derivados (pronóstico, exposición, acción) y la
huella SHA256 de los precios, no los precios de EODHD.

Ver `docs/plan_paper_trading.md`.
