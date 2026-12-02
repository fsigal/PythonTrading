"""Registro prospectivo, de solo agregado y encadenado por hash.

Cada línea del archivo JSONL es una recomendación escrita después del cierre
de `fecha_decision` y antes de conocer el retorno que va a ganar. Cada entrada
guarda el hash de la anterior; modificar o borrar una línea rompe la cadena y
`leer_registro` falla. La marca de tiempo verificable externamente es el commit
en GitHub que agrega la línea.

Una recomendación es **válida** (prospectiva) solo si se registró antes de la
apertura (09:30 de Nueva York) de la sesión siguiente. El motor se niega a
registrar fuera de plazo; la evaluación lo vuelve a verificar con el calendario
real de sesiones.

El registro no contiene precios de EODHD, solo valores derivados y la huella
SHA256 de la serie usada.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from .regla import ID_REGLA, Decision

NUEVA_YORK = ZoneInfo("America/New_York")
APERTURA = time(9, 30)
HASH_GENESIS = "0" * 64


class RegistroCorruptoError(ValueError):
    pass


class RegistroFueraDePlazoError(PermissionError):
    pass


def _hash(entrada: dict) -> str:
    cuerpo = {k: v for k, v in entrada.items() if k != "hash"}
    texto = json.dumps(cuerpo, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(texto.encode()).hexdigest()


def huella_precios(precios_ajustados: pd.Series) -> str:
    texto = "\n".join(f"{d.date().isoformat()},{v:.6f}"
                      for d, v in precios_ajustados.items())
    return hashlib.sha256(texto.encode()).hexdigest()


def apertura_siguiente_dia_habil(fecha: date) -> datetime:
    """09:30 de Nueva York del siguiente día de semana (cota conservadora: ignora feriados)."""
    d = fecha + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return datetime.combine(d, APERTURA, tzinfo=NUEVA_YORK)


def apertura(fecha: date) -> datetime:
    return datetime.combine(fecha, APERTURA, tzinfo=NUEVA_YORK)


def leer_registro(ruta: str | Path) -> list[dict]:
    """Lee y verifica la cadena completa. Falla ante cualquier alteración."""
    ruta = Path(ruta)
    if not ruta.exists():
        return []
    entradas = []
    previo = HASH_GENESIS
    fecha_previa = ""
    for i, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            raise RegistroCorruptoError(f"Línea {i} vacía.")
        e = json.loads(linea)
        if e.get("hash_anterior") != previo:
            raise RegistroCorruptoError(f"Línea {i}: hash_anterior no coincide.")
        if e.get("hash") != _hash(e):
            raise RegistroCorruptoError(f"Línea {i}: el contenido fue modificado.")
        if e["fecha_decision"] <= fecha_previa:
            raise RegistroCorruptoError(f"Línea {i}: fechas no crecientes.")
        previo, fecha_previa = e["hash"], e["fecha_decision"]
        entradas.append(e)
    return entradas


def agregar(ruta: str | Path, decision: Decision, huella: str,
            version_codigo: str | None = None, ahora: datetime | None = None,
            regla: str = ID_REGLA, extra: dict | None = None) -> dict | None:
    """Agrega la decisión al registro. Devuelve None si esa fecha ya estaba registrada."""
    ruta = Path(ruta)
    ahora = ahora or datetime.now(timezone.utc)
    if ahora.tzinfo is None:
        raise ValueError("`ahora` debe tener zona horaria.")
    entradas = leer_registro(ruta)
    if entradas and entradas[-1]["fecha_decision"] >= decision.fecha_decision:
        if entradas[-1]["fecha_decision"] == decision.fecha_decision:
            return None
        raise RegistroCorruptoError("La decisión es anterior a la última registrada.")
    if entradas and entradas[-1]["regla"] != regla:
        raise RegistroCorruptoError("El registro pertenece a otra regla.")
    fecha = date.fromisoformat(decision.fecha_decision)
    limite = apertura_siguiente_dia_habil(fecha)
    if ahora >= limite:
        raise RegistroFueraDePlazoError(
            f"La decisión del {fecha} debía registrarse antes de {limite.isoformat()}; "
            "ya no es prospectiva y no se registra.")
    previa = entradas[-1]["exposicion"] if entradas else None
    if previa is not None and abs(previa - decision.exposicion_previa) > 1e-12:
        raise ValueError("La decisión no se calculó con la exposición vigente del registro.")
    entrada = {
        "regla": regla,
        **asdict(decision),
        **(extra or {}),
        "registrado_en": ahora.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "huella_precios": huella,
        "version_codigo": version_codigo,
        "hash_anterior": entradas[-1]["hash"] if entradas else HASH_GENESIS,
    }
    entrada["hash"] = _hash(entrada)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False, sort_keys=True) + "\n")
    return entrada


def exposicion_vigente(entradas: list[dict]) -> float | None:
    return entradas[-1]["exposicion"] if entradas else None
