"""Motor diario de recomendaciones y paper trading (regla V1 del paso 3).

Sin dinero real ni broker: `broker_execution` sigue DISABLED. Ver
docs/plan_paper_trading.md.
"""
from .regla import ID_REGLA, Decision, decidir, pronostico_ewma
from .registro import (RegistroCorruptoError, RegistroFueraDePlazoError, agregar,
                       huella_precios, leer_registro)
from .simulacion import simular, validar_plazos
from .cartera_6040 import ID_REGLA_6040, decidir_6040, indice_6040, simular_6040

__all__ = ["ID_REGLA", "Decision", "decidir", "pronostico_ewma",
           "RegistroCorruptoError", "RegistroFueraDePlazoError", "agregar",
           "huella_precios", "leer_registro", "simular", "validar_plazos",
           "ID_REGLA_6040", "decidir_6040", "indice_6040", "simular_6040"]
