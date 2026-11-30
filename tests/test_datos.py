import os
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from trading_research.datos import (
    PRIMERA_FECHA_BLOQUEADA,
    DatosInvalidosError,
    MuestraBloqueadaError,
    cargar_eodhd,
    retornos_log,
    sha256_archivo,
)

CABECERA = '"date","open","high","low","close","adjusted_close","volume"\n'


def _csv(tmp_path: Path, filas: list[str]) -> Path:
    p = tmp_path / "eod.csv"
    p.write_text(CABECERA + "\n".join(filas) + "\n")
    return p


FILAS_OK = [
    '"2019-12-30",100,101,99,100.5,90.1,1000',
    '"2019-12-31",100.5,102,100,101,90.5,1100',
    '"2020-01-02",101,103,100.5,102,91.4,1200',
    '"2022-12-30",110,111,109,110.5,100.0,1300',
    '"2023-01-03",999,999,999,999,999,1',      # bloqueado
    '"2026-10-16",nan,x,,,,',                  # bloqueado y corrupto: no se toca
]


def test_descarta_fechas_bloqueadas(tmp_path):
    df = cargar_eodhd(_csv(tmp_path, FILAS_OK), "validacion")
    assert df.index.max().date() == date(2022, 12, 30)
    assert (df.index.date < PRIMERA_FECHA_BLOQUEADA).all()
    assert len(df) == 4


def test_solo_desarrollo(tmp_path):
    df = cargar_eodhd(_csv(tmp_path, FILAS_OK), "desarrollo")
    assert df.index.max().date() == date(2019, 12, 31)


@pytest.mark.parametrize("seg", ["final_locked_test", "post_lock_quarantine"])
def test_segmento_bloqueado_falla(tmp_path, seg):
    with pytest.raises(MuestraBloqueadaError):
        cargar_eodhd(_csv(tmp_path, FILAS_OK), seg)


def test_sha256_incorrecto_falla(tmp_path):
    with pytest.raises(DatosInvalidosError, match="SHA256"):
        cargar_eodhd(_csv(tmp_path, FILAS_OK), sha256_esperado="0" * 64)


@pytest.mark.parametrize("fila,mensaje", [
    ('"2020-01-03",101,103,100.5,,91.4,1200', "faltantes"),
    ('"2020-01-03",101,103,100.5,-1,91.4,1200', "no positivos"),
    ('"2020-01-04",101,103,100.5,102,91.4,1200', "fin de semana"),
    ('"2020-01-03",101,100,100.5,102,91.4,1200', "high/low"),
    ('"2020-01-02",101,103,100.5,102,91.4,1200', "duplicadas"),
    ('"2020-13-03",101,103,100.5,102,91.4,1200', "fechas"),
])
def test_controles_fail_closed(tmp_path, fila, mensaje):
    filas = FILAS_OK[:3] + [fila] + FILAS_OK[3:]
    with pytest.raises(DatosInvalidosError, match=mensaje):
        cargar_eodhd(_csv(tmp_path, filas))


def test_retornos_log(tmp_path):
    df = cargar_eodhd(_csv(tmp_path, FILAS_OK))
    r = retornos_log(df)
    assert len(r) == len(df) - 1
    assert r.iloc[0] == pytest.approx(0.0044296, abs=1e-6)


# --- Snapshot real (opcional): definir TR_EODHD_CSV con la ruta del archivo ---
SHA_SNAPSHOT = "5264efc014f058349c57027f2964ecb649101f3950939ceda4fcfc38d2f855c7"
RUTA_REAL = os.environ.get("TR_EODHD_CSV")


@pytest.mark.skipif(not RUTA_REAL, reason="TR_EODHD_CSV no definido")
def test_snapshot_real():
    assert sha256_archivo(RUTA_REAL) == SHA_SNAPSHOT
    df = cargar_eodhd(RUTA_REAL, "validacion", sha256_esperado=SHA_SNAPSHOT)
    assert df.index.min().date() == date(2010, 1, 4)
    assert df.index.max().date() <= date(2022, 12, 31)
    assert len(df) == 3272
