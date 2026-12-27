"""Bords de l'enrobé mesurés au mètre (data/reference/bords_mesures.csv), prêts à servir à l'étape 07.

Écrits par scripts/bords_chaussee.py : intensité du LiDAR brut + photos 360° redressées, deux mesures indépendantes qui
se confirment. L'étape 07 les prend à la place de sa propre détection, qui comptait dans la route les accotements plats
et les aires de gravier. Sans le fichier, l'étape 07 travaille comme avant.
"""
from __future__ import annotations

import csv
import functools
from pathlib import Path

import numpy as np

FICHIER = Path(__file__).resolve().parents[1] / "data" / "reference" / "bords_mesures.csv"


@functools.lru_cache(maxsize=1)
def lire():
    if not FICHIER.exists():
        return None
    with open(FICHIER, encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    a = lambda *k: np.array([[float(r[c]) for c in k] for r in L])
    return {"pk": a("pk_releve_m")[:, 0], "gauche": a("x_gauche", "y_gauche"), "droite": a("x_droite", "y_droite"),
            "recouvert": a("recouvert_gauche_m", "recouvert_droite_m"), "pont": a("pont")[:, 0] > 0}


def couper(xy, nr, portee=14.0):
    """Écart signé (> 0 à droite) de chaque bord mesuré sur la normale de chaque station ; NaN hors du relevé.
    Le bord coupé est celui de la même portion de route : on part de la station du relevé la plus proche."""
    from scipy.spatial import cKDTree
    B = lire(); out = np.full((len(xy), 2), np.nan)
    if B is None:
        return out
    mil = (B["gauche"] + B["droite"]) / 2; d, k0 = cKDTree(mil).query(xy); tg = np.column_stack([-nr[:, 1], nr[:, 0]])
    n = len(mil)
    for c, nom in enumerate(("gauche", "droite")):
        P = B[nom]
        for i in range(len(xy)):
            if d[i] > portee or (k0[i] in (0, n - 1) and abs((mil[k0[i]] - xy[i]) @ tg[i]) > 0.6):
                continue
            a, b = max(0, k0[i] - 14), min(n, k0[i] + 15); v = P[a:b] - xy[i]
            u, w = v @ tg[i], v @ nr[i]                                   # le long et en travers de la route
            j = np.flatnonzero(u[:-1] * u[1:] <= 0)
            if not len(j):
                q = np.abs(u).argmin()
                if abs(u[q]) < 0.6:
                    out[i, c] = w[q]
                continue
            j = j[np.abs(j + a - k0[i]).argmin()]; f = u[j] / (u[j] - u[j + 1]) if u[j] != u[j + 1] else 0.0
            out[i, c] = w[j] + f * (w[j + 1] - w[j])
    return out
