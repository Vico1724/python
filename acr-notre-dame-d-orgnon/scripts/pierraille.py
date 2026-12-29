"""Pierres éparses des accotements et du pied des talus (29/12/2026).

Demande du directeur : « ce que le pilote voit doit ressembler à la vraie route, mètre par mètre ». Au pied des parois et des talus, les photos 360°
montrent des pierres claires de 5 à 30 cm, tombées de la roche ; notre sol y était lisse. La carte des cailloux (scripts/15b_sols_du_jeu.py, d'après les
relevés et les photos) dit où ; les pierres sont celles du projet (scripts/pierres_calcaires.py), sans choc. Place et taille de chaque pierre tirées au
sort, graine fixe. Appelé par 16_paquet_unreal.py (herbes_du_bord).
"""
from __future__ import annotations

import numpy as np

PAR_M2 = 6.0                       # pierres par m² là où le sol n'est que cailloux
LARGE_M = (0.22, 6.5)              # du bord de l'enrobé
TAILLE_M = (0.09, 0.50, 0.05, 0.32)  # médiane, dispersion (logarithme), plus petite, plus grosse


def semer(cailloux, A, bords, libre, graine=2912):
    """cailloux(xy) : part de cailloux du sol, 0 à 1 ; A : axe, bords : (gauche, droite), un point par mètre (x, y en premier) ; libre(xy) : distance à ce qui doit
    rester net (chaussée, aires, cunette). Rend xy (n, 2), taille (n) et numéro du modèle de pierre (0 à 2)."""
    rng = np.random.default_rng(graine); X = []; n = int(PAR_M2 * (LARGE_M[1] - LARGE_M[0]))
    for b in bords:
        nrm = b[:, :2] - A[:, :2]; nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9); tan = np.gradient(b[:, :2], axis=0); k = np.repeat(np.arange(len(b)), n)
        X.append(b[k, :2] + nrm[k] * rng.uniform(*LARGE_M, (len(k), 1)) + tan[k] * rng.uniform(-0.5, 0.5, (len(k), 1)))
    X = np.vstack(X); X = X[rng.random(len(X)) < np.clip(cailloux(X), 0.0, 1.0) ** 1.3]; d = libre(X); X, d = X[d > 0.06], d[d > 0.06]; m, s, a, b = TAILLE_M
    t = np.clip(m * np.exp(s * rng.normal(size=len(X))), a, b); t = np.minimum(t, 0.06 + 0.12 * d); return X, t, rng.integers(0, 3, len(X))          # au ras de l'enrobé, de petites pierres seulement
