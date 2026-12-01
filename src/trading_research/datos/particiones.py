"""Particiones cronológicas de la arquitectura EODHD.

Fuente: documento del proyecto, sección 3.1. Los segmentos bloqueados no se
pueden leer desde este paquete: cualquier intento termina en error (fail-closed).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class Segmento:
    nombre: str
    inicio: date
    fin: date  # inclusive
    accesible: bool


SEGMENTOS: tuple[Segmento, ...] = (
    Segmento("desarrollo", date(2010, 1, 1), date(2019, 12, 31), True),
    Segmento("validacion", date(2020, 1, 1), date(2022, 12, 31), True),
    Segmento("final_locked_test", date(2023, 1, 1), date(2026, 9, 29), False),
    Segmento("post_lock_quarantine", date(2026, 9, 30), date(2026, 10, 16), False),
)

# Primera fecha que no se puede leer. Todo lo posterior también queda bloqueado,
# incluidos datos nuevos que aún no tienen segmento asignado.
PRIMERA_FECHA_BLOQUEADA: date = date(2023, 1, 1)


class MuestraBloqueadaError(PermissionError):
    """Se intentó acceder a un segmento bloqueado."""


def segmento(nombre: str) -> Segmento:
    for s in SEGMENTOS:
        if s.nombre == nombre:
            return s
    raise KeyError(f"Segmento desconocido: {nombre!r}")


def ultima_fecha_accesible(hasta_segmento: str) -> date:
    """Fecha final (inclusive) permitida al pedir datos hasta `hasta_segmento`."""
    s = segmento(hasta_segmento)
    if not s.accesible:
        raise MuestraBloqueadaError(
            f"El segmento {s.nombre!r} ({s.inicio} a {s.fin}) está bloqueado. "
            "Su apertura requiere autorización explícita (bloqueo B04)."
        )
    return s.fin


# ----------------------------------------------------------------------------- apertura

# Apertura única de la muestra bloqueada (paso 9, docs/plan_paso9_ensamble.md).
# Solo la habilita `autorizar_apertura`, que exige el plan marcado como aprobado
# por el usuario. Sin esa llamada, nada posterior al 31/12/2022 se puede leer.
_APERTURA: date | None = None
MARCA_APROBADO = "Estado: **aprobado"


def autorizar_apertura(hasta: date, plan: Path) -> None:
    """Permite leer hasta `hasta` (inclusive) si `plan` está marcado como aprobado."""
    global _APERTURA
    texto = Path(plan).read_text(encoding="utf-8")
    if MARCA_APROBADO not in texto:
        raise MuestraBloqueadaError(
            f"{plan} no está aprobado por el usuario: la muestra bloqueada sigue cerrada.")
    _APERTURA = hasta


def cerrar_apertura() -> None:
    global _APERTURA
    _APERTURA = None


def limite_lectura() -> date:
    """Última fecha legible: 31/12/2022, salvo apertura autorizada."""
    return _APERTURA if _APERTURA is not None else PRIMERA_FECHA_BLOQUEADA - timedelta(days=1)
