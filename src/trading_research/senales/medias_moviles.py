"""Moving Average Crossover (sección 4.1).

s_t = 1 si MA_corta,t > MA_larga,t; 0 en otro caso.
La señal usa el cierre del día t. El motor de backtesting la aplica al retorno
de t+1, de modo que no hay información del futuro.
"""
from __future__ import annotations

import pandas as pd


def senal_mac(precios: pd.Series, corta: int, larga: int) -> pd.Series:
    if not (0 < corta < larga):
        raise ValueError("Se requiere 0 < corta < larga.")
    ma_c = precios.rolling(corta, min_periods=corta).mean()
    ma_l = precios.rolling(larga, min_periods=larga).mean()
    s = (ma_c > ma_l).astype(float)
    s[ma_l.isna()] = 0.0  # sin exposición hasta tener la media larga completa
    s.name = f"mac_{corta}_{larga}"
    return s


def senal_buy_and_hold(precios: pd.Series) -> pd.Series:
    return pd.Series(1.0, index=precios.index, name="buy_and_hold")
