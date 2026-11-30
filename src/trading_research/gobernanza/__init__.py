"""Estado operativo del proyecto (sección 13). Solo se cambia con una decisión
documentada en docs/decisiones.md."""
from __future__ import annotations

from types import MappingProxyType

ESTADO_OPERATIVO = MappingProxyType({
    "freeze_readiness": "NOT_READY",
    "implementation_frozen": False,
    "confirmatory_budget": 0,
    "confirmatory_authorization": False,
    "operational_authorized": False,
    "signal_eligible": False,
    "broker_execution": "DISABLED",
    # Motor diario simulado (sin dinero real ni broker). Decisión 2026-11-30.
    "paper_trading": "ENABLED",
})


class OperacionNoAutorizadaError(PermissionError):
    pass


def exigir_autorizacion(clave: str) -> None:
    """Detiene la ejecución si el permiso `clave` no está habilitado."""
    valor = ESTADO_OPERATIVO[clave]
    if valor not in (True, "ENABLED") and not (isinstance(valor, int)
                                              and not isinstance(valor, bool)
                                              and valor > 0):
        raise OperacionNoAutorizadaError(f"{clave} = {valor!r}")
