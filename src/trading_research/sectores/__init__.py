"""Momentum sectorial (paso 6, parte A; docs/plan_paso6_momentum_sectorial.md)."""
from .datos import SECTORES, cargar_sectores
from .senales import (diferir_una_sesion, pesos_aleatorios, pesos_igual_peso,
                      pesos_momentum_sectorial)

__all__ = ["SECTORES", "cargar_sectores", "diferir_una_sesion", "pesos_aleatorios",
           "pesos_igual_peso", "pesos_momentum_sectorial"]
