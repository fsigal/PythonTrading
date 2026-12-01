"""Industrias estadísticas y momentum de industria (paso 6, parte B).

Sin clasificación sectorial en los datos, cada mes se agrupan las acciones
elegibles por la correlación de sus retornos residuales (retorno menos el
promedio equiponderado del universo) en las `ventana` sesiones hasta `hasta`,
con agrupamiento jerárquico de Ward sobre la distancia √(2(1−ρ)). Solo usa
precios anteriores a la decisión.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from .senales import momentum

K_INDUSTRIAS = 20
VENTANA = 252
OBS_MINIMAS = 200


def industrias_estadisticas(p: pd.DataFrame, hasta: int, univ: pd.Index, k: int = K_INDUSTRIAS,
                            ventana: int = VENTANA, obs_minimas: int = OBS_MINIMAS) -> pd.Series:
    """Etiqueta de industria (1..k) por ticker de `univ` con datos suficientes."""
    ini = hasta - ventana
    if ini < 0 or len(univ) < k:
        return pd.Series(dtype=int)
    r = p.iloc[ini : hasta + 1][univ].pct_change(fill_method=None).iloc[1:]
    r = r.loc[:, r.notna().sum() >= obs_minimas]
    if r.shape[1] < k:
        return pd.Series(dtype=int)
    res = r.sub(r.mean(axis=1), axis=0)
    z = (res - res.mean()) / res.std(ddof=1)
    z = z.loc[:, np.isfinite(z.std(ddof=1))]
    Z = z.fillna(0.0).to_numpy()
    n_obs = z.notna().to_numpy().astype(float)
    # Correlación con pares de observaciones disponibles (los NaN aportan 0).
    rho = (Z.T @ Z) / np.maximum(n_obs.T @ n_obs - 1, 1)
    rho = np.clip((rho + rho.T) / 2, -1, 1)
    np.fill_diagonal(rho, 1.0)
    dist = np.sqrt(np.maximum(2 * (1 - rho), 0))
    np.fill_diagonal(dist, 0.0)
    enlace = linkage(squareform(dist, checks=False), method="ward")
    etiquetas = fcluster(enlace, t=k, criterion="maxclust")
    return pd.Series(etiquetas, index=z.columns, name="industria")


def selector_momentum_industria(p: pd.DataFrame, meses: int = 6, top: int = 4,
                                k: int = K_INDUSTRIAS, registro: list | None = None):
    """Selector para `backtest_mensual`: acciones de las `top` industrias con mayor
    retorno promedio de `meses` meses (incluido el último). `registro` guarda, si se
    pasa, el tamaño de cada industria por fecha (diagnóstico)."""

    def seleccionar(hasta: int, univ: pd.Index) -> pd.Index:
        etiq = industrias_estadisticas(p, hasta, univ, k=k)
        if etiq.empty:
            return pd.Index([])
        ret = momentum(p, hasta, meses=meses, salto=0).reindex(etiq.index)
        puntaje = ret.groupby(etiq).mean().dropna()
        orden = puntaje.sort_index().sort_values(ascending=False, kind="mergesort")
        mejores = set(orden.index[:top])
        if registro is not None:
            registro.append({"hasta": p.index[hasta], "tamanos": etiq.value_counts().to_dict(),
                             "elegidas": sorted(int(x) for x in mejores)})
        return pd.Index(sorted(etiq.index[etiq.isin(mejores)]))

    return seleccionar
