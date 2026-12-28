"""Jusqu'où les vraies branches avancent au-dessus de la route, et à quelle hauteur (28/12/2026).

    python scripts/gabarit_vegetation.py mesurer     # nuage laser -> data/reference/gabarit_vegetation.npz (cloud seulement, 30 s)

Une règle de prudence (aucune branche au-dessus de l'enrobé sous 4,3 m) rétrécissait les houppiers du bord : le poirier du PK 5870 n'avait
plus que 2,8 m de large au lieu de 6,4. Le directeur l'avait annoncé : « les règles bords ouverts et dégagement des branches ont déjà
supprimé ou rapetissé à tort de grands arbres ». La vraie hauteur libre est donc lue dans le nuage laser : par mètre de route, par côté et
par tranche de 50 cm comptée depuis le bord de l'enrobé vers l'axe, la hauteur (au-dessus de la route) de la branche la plus basse.
Sous LIBRE_M, rien ne dépasse, quoi que dise le laser : c'est la place des voitures.
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

FICHIER = Path(__file__).resolve().parents[1] / "data" / "reference" / "gabarit_vegetation.npz"
PK0, TRANCHES, LARGE, UNITE, LIBRE_M = -60, 6, 0.5, 0.25, 2.4      # premier PK ; tranches de 50 cm au-dessus de la route ; pas des hauteurs ; hauteur toujours libre


def mesurer():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "outils")); import controle_feuillage as cf
    I, pk, t, b, zr, zs, xy, L = cf.scene(); n = int(np.ceil(pk.max())) - PK0 + 1; H = np.full((2, n, TRANCHES), 255, np.uint8); g = np.flatnonzero((b < 0) & (b > -LARGE * TRANCHES))
    k = (-b[g] / LARGE).astype(int); s = np.round(pk[g] - PK0).astype(int); c = (t[g] > 0).astype(int); C = L[g]; e0 = int(np.ceil((1.0 - cf.BAS) / cf.PAS)); D = C[:, e0:]; vu = D.any(1); h = (cf.BAS + (e0 + D.argmax(1)) * cf.PAS) / UNITE
    np.minimum.at(H, (c[vu], np.clip(s[vu], 0, n - 1), k[vu]), h[vu].astype(np.uint8)); np.savez_compressed(FICHIER, bas=H)
    for q, nom in enumerate(("gauche", "droite")):
        print(nom, "part de la route couverte sous 4,3 m, par tranche de 50 cm :", [f"{(H[q, :, i] * UNITE < 4.3).mean():.0%}" for i in range(TRANCHES)])


@lru_cache(maxsize=1)
def lire():
    """(2 côtés, un par mètre depuis PK0, TRANCHES) : hauteur libre en m sous la branche la plus basse ; 99 = aucune branche."""
    H = np.load(FICHIER)["bas"].astype(float) * UNITE; H[H > 60] = 99.0; return H


def avancee(pk, t, autour=1.5):
    """Fonction h -> de combien (m) les vraies branches dépassent sur l'enrobé à la hauteur h au-dessus de la route, au droit de ce PK."""
    H = lire()[int(t > 0)]; a, b = int(np.clip(round(pk - PK0 - autour), 0, len(H) - 1)), int(np.clip(round(pk - PK0 + autour), 0, len(H) - 1)); bas = np.maximum(H[a:b + 1].min(0), LIBRE_M); loin = LARGE * (np.arange(TRANCHES) + 1)
    return lambda h: np.where(np.asarray(h)[..., None] + 0.25 >= bas, loin, 0.0).max(-1)


if __name__ == "__main__":
    mesurer() if sys.argv[1:] == ["mesurer"] else print(__doc__)
