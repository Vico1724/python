"""Pieds des arbres : jamais au milieu d'une paroi (29/12/2026).

Un arbre du haut d'une paroi, placé à cinquante centimètres près, tombait dans la face de la roche : son pied descendait d'un à trois mètres et un tronc nu barrait la paroi (PK 847,
1102, 1104 et onze autres, vus sur les photos). Quand le relief laser (roche_lidar.py) montre de la roche raide au-dessus du pied, l'arbre recule jusqu'à la crête, 2,6 m au plus ;
s'il n'y a pas de crête à portée, il garde son feuillage et perd son tronc. Les troncs que plusieurs photos placent ensemble ne bougent pas. Appelé par 10b_vegetation_reelle.py.
"""
from __future__ import annotations

import numpy as np

AU_DESSUS_M, RAIDE_DEG, RECUL_M, DOUCE = 0.8, 50.0, 2.6, 1.0      # roche au-dessus du pied, pente ici, recul au plus, pente (m par m) à partir de laquelle un arbre tient


def _profils(xy, ext, e):
    """Altitude du sol (relief laser à 50 cm, lu entre les mailles : lu à la maille près, le talus devient un escalier) le long de chaque direction."""
    from pathlib import Path

    import rasterio
    from rasterio.windows import Window
    from scipy.ndimage import map_coordinates
    Z = np.full((len(xy), len(e)), np.nan)
    with rasterio.open(Path(__file__).resolve().parents[1] / "data" / "raw" / "mnt_lidarhd_50cm.tif") as s:
        for k, (p, d) in enumerate(zip(xy, ext)):
            c, l = ~s.transform * tuple(p); c0, l0 = int(c) - 9, int(l) - 9; G = s.read(1, window=Window(c0, l0, 19, 19), boundless=True, fill_value=np.nan).astype(float); Q = p + d * e[:, None]; u, v = ~s.transform * (Q[:, 0], Q[:, 1]); Z[k] = map_coordinates(np.where(G < -1000, np.nan, G), [v - 0.5 - l0, u - 0.5 - c0], order=1, mode="nearest")
    return Z


def vers_la_crete(xy, ext, arbre, sur, sol):
    """xy (n, 2) : pieds ; ext : direction qui s'éloigne de la route ; arbre : les lignes concernées ; sur : troncs bien placés, à laisser ; sol(xy) : altitude.
    Rend les pieds corrigés, et vrai là où aucun pied n'est possible."""
    from scipy.spatial import cKDTree

    import roche_lidar
    R, _ = roche_lidar.charger(); X = np.vstack([P[M] for P, M, *_ in (R[c] for c in "gd")]); T = cKDTree(X[:, :2]); out = np.array(xy, float); sans = np.zeros(len(out), bool); J = np.flatnonzero(arbre & ~sur)
    J = J[T.query(out[J])[0] < 0.6]; e = np.arange(0.0, RECUL_M + 1.05, 0.1); Z = _profils(out[J], ext[J], e); V = T.query_ball_point(out[J] + 0.35 * ext[J], 0.6); haut = np.array([X[v][:, 2].max() - z if len(v) >= 8 else 0.0 for v, z in zip(V, Z[:, 0])])
    pente = (Z[:, 5:-5] - Z[:, :-10]) / 0.5; suite = Z[:, 10:] - Z[:, :-10]; n = 0                                     # pente sur 50 cm, montée du mètre qui suit
    for k, i in enumerate(J):
        if not haut[k] > AU_DESSUS_M or not pente[k, 0] > np.tan(np.radians(RAIDE_DEG)):
            continue
        ok = np.flatnonzero((pente[k] < DOUCE) & (suite[k] < 0.9)); n += 1
        if len(ok):
            out[i] += ext[i] * (e[ok[0]] + 0.15)                              # un peu en arrière de l'arête
        else:
            sans[i] = True
    return out, sans, {"remontes_sur_la_crete": n - int(sans.sum()), "sans_tronc": int(sans.sum())}
