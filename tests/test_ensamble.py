"""Paso 9: puntaje del ensamble y apertura controlada de la muestra bloqueada."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from trading_research.datos import particiones
from trading_research.datos.particiones import MuestraBloqueadaError, autorizar_apertura, limite_lectura
from trading_research.seccion_cruzada import Panel
from trading_research.seccion_cruzada.ensamble import armar_selector, puntaje_ensamble, tabla_factores


def test_puntaje_promedia_rangos_y_exige_cuatro_factores():
    f = pd.DataFrame({
        "valor": [0.1, 0.2, 0.3, np.nan],
        "rentabilidad": [0.3, 0.2, 0.1, 0.5],
        "momentum": [0.0, 0.1, 0.2, 0.3],
        "baja_vol": [-0.3, -0.2, -0.1, -0.1],
    }, index=list("ABCD"))
    p = puntaje_ensamble(f, pd.Index(list("ABCD")))
    assert list(p.index) == list("ABC")  # D no tiene valor
    # Rangos pct entre 3: A = (1/3 + 1 + 1/3 + 1/3)/4, C = (1 + 1/3 + 1 + 1)/4
    assert p["A"] == pytest.approx((1 / 3 + 1 + 1 / 3 + 1 / 3) / 4)
    assert p["C"] == pytest.approx((1 + 1 / 3 + 1 + 1) / 4)
    assert p.idxmax() == "C"


def test_selector_quintil_excluye_financieras():
    n = 20
    idx = [f"T{i:02d}" for i in range(n)]
    f = pd.DataFrame({c: np.arange(n, dtype=float) for c in ("valor", "rentabilidad", "momentum", "baja_vol")},
                     index=idx)
    sel = armar_selector({5: f}, excluidas={"T19"}, fraccion=0.2)
    out = sel(5, pd.Index(idx))
    assert "T19" not in out
    assert list(out) == ["T18", "T17", "T16", "T15"]  # 19 válidas → round(3,8) = 4


def test_tabla_factores_usa_solo_datos_hasta_corte():
    fechas = pd.bdate_range("2020-01-01", periods=300)
    rng = np.random.default_rng(0)
    p = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.01, (300, 3)), axis=0)), index=fechas, columns=list("XYZ"))
    sb = pd.DataFrame({"B1": [0.1, 0.2, 0.3], "B2": [0.3, 0.2, 0.1]}, index=list("XYZ"))
    a = tabla_factores(sb, p, 280)
    p2 = p.copy()
    p2.iloc[281:] = 999.0
    b = tabla_factores(sb, p2, 280)
    pd.testing.assert_frame_equal(a, b)


def test_apertura_exige_plan_aprobado(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text("Estado: **borrador, pendiente de aprobación del usuario.**")
    with pytest.raises(MuestraBloqueadaError):
        autorizar_apertura(date(2026, 11, 30), plan)
    assert limite_lectura() == date(2022, 12, 31)
    fechas = pd.bdate_range("2022-12-01", "2023-01-31")
    df = pd.DataFrame(1.0, index=fechas, columns=["A"])
    with pytest.raises(MuestraBloqueadaError):
        Panel(df, df, df)
    plan.write_text("Estado: **aprobado por el usuario el 01/12/2026**")
    try:
        autorizar_apertura(date(2026, 11, 30), plan)
        assert limite_lectura() == date(2026, 11, 30)
        Panel(df, df, df)  # ya no falla
    finally:
        particiones.cerrar_apertura()
    assert limite_lectura() == date(2022, 12, 31)

