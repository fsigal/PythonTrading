"""Motor diario de recomendaciones y paper trading (regla V1 del paso 3).

Sin dinero real ni broker: `broker_execution` sigue DISABLED. Ver
docs/plan_paper_trading.md.
"""
from .regla import ID_REGLA, Decision, decidir, pronostico_ewma
from .registro import (RegistroCorruptoError, RegistroFueraDePlazoError, agregar,
                       huella_precios, leer_registro)
from .simulacion import simular, validar_plazos

__all__ = ["ID_REGLA", "Decision", "decidir", "pronostico_ewma",
           "RegistroCorruptoError", "RegistroFueraDePlazoError", "agregar",
           "huella_precios", "leer_registro", "simular", "validar_plazos"]
