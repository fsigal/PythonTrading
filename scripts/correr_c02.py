"""Corrida EXPLORATORIA de C02 (GARCH(1,1) vs. EWMA) sobre SPY 2010–2022.

No es la prueba confirmatoria: usa muestras de desarrollo y validación que ya
fueron observadas. Los datos desde 2023 no se leen (ver trading_research.datos).

Uso:
    python scripts/correr_c02.py RUTA_CSV_EODHD DIRECTORIO_SALIDA
"""
from __future__ import annotations

import json
import platform
import sys
from pathlib import Path

import numpy as np
import scipy

from trading_research import __version__
from trading_research.datos import cargar_eodhd, retornos_log, segmento, sha256_archivo
from trading_research.evaluacion import prueba_unilateral_hac, qlike
from trading_research.volatilidad import pronosticos_c02

SHA_SNAPSHOT = "5264efc014f058349c57027f2964ecb649101f3950939ceda4fcfc38d2f855c7"


def resumen(f, nombre):
    d = f["qlike_ewma"].to_numpy() - f["qlike_garch"].to_numpy()
    p = prueba_unilateral_hac(d)
    return {
        "tramo": nombre,
        "desde": str(f.index.min().date()), "hasta": str(f.index.max().date()),
        "T": p.T, "qlike_garch_media": float(f["qlike_garch"].mean()),
        "qlike_ewma_media": float(f["qlike_ewma"].mean()),
        "media_d": p.media_d, "estadistico_t": p.estadistico,
        "valor_p_unilateral": p.valor_p, "rezagos_hac": p.rezagos,
        "rechaza_h0_al_5pct": p.rechaza_h0,
        "proporcion_dias_d_positivo": float(np.mean(d > 0)),
    }


def main(ruta_csv: str, salida: str) -> None:
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    precios = cargar_eodhd(ruta_csv, "validacion", sha256_esperado=SHA_SNAPSHOT)
    r = retornos_log(precios)
    f = pronosticos_c02(r)
    f["qlike_garch"] = qlike(f["h_garch"], f["r2"])
    f["qlike_ewma"] = qlike(f["h_ewma"], f["r2"])

    fin_dev = segmento("desarrollo").fin
    tramos = [resumen(f, "total")]
    dev = f[f.index.date <= fin_dev]
    val = f[f.index.date > fin_dev]
    if len(dev) > 1:
        tramos.append(resumen(dev, "desarrollo"))
    if len(val) > 1:
        tramos.append(resumen(val, "validacion"))

    f.to_csv(out / "pronosticos.csv", float_format="%.12g")
    meta = {
        "advertencia": "Corrida exploratoria sobre muestras ya observadas. "
                       "No es evidencia confirmatoria.",
        "archivo": Path(ruta_csv).name, "sha256": sha256_archivo(ruta_csv),
        "observaciones_precios": len(precios), "retornos": len(r),
        "ultima_fecha_leida": str(precios.index.max().date()),
        "reestimaciones_garch": int(f["t_estimacion"].nunique()),
        "version_paquete": __version__, "python": platform.python_version(),
        "numpy": np.__version__, "scipy": scipy.__version__,
        "resultados": tramos,
    }
    (out / "resumen.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:3])
