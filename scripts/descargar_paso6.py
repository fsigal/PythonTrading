"""Descarga de EODHD los precios del paso 6 (parte A, sectores) (hasta 2022-12-31, nunca después).

Token en la variable de entorno EODHD_API_TOKEN. Los CSV no se suben al repo.

Uso:
    python scripts/descargar_paso6.py DIRECTORIO
"""
from __future__ import annotations

import os
import sys
import time
import urllib.request
from pathlib import Path

from trading_research.datos.particiones import PRIMERA_FECHA_BLOQUEADA
from trading_research.sectores.datos import simbolos

DESDE = "1985-01-01"
HASTA = "2022-12-31"
assert HASTA < PRIMERA_FECHA_BLOQUEADA.isoformat()


def main(directorio: str) -> None:
    token = os.environ["EODHD_API_TOKEN"]
    d = Path(directorio)
    d.mkdir(parents=True, exist_ok=True)
    for s in simbolos():
        url = (f"https://eodhd.com/api/eod/{s}?api_token={token}&fmt=csv"
               f"&from={DESDE}&to={HASTA}")
        for intento in range(4):
            try:
                with urllib.request.urlopen(url, timeout=60) as resp:
                    (d / f"{s}.csv").write_bytes(resp.read())
                break
            except OSError:
                time.sleep(2 ** intento)
        else:
            raise RuntimeError(f"No se pudo descargar {s}")
        print(s)


if __name__ == "__main__":
    main(sys.argv[1])
