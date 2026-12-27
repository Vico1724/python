"""Nuage LiDAR HD brut autour de la route (IGN, dalles COPC classées) : extraction du couloir et lectures communes.

    python scripts/lidar_brut.py extraire        # 10 dalles -> /home/user/donnees/lidar/couloir/*.npy (1 à 2 min)

Le MNT à 50 cm rabote les parois, les parapets et les murets ; le nuage brut (10 à 30 points par m²) les garde. On conserve
tous les points à moins de RAYON m de l'axe, avec leur classe (2 sol, 3-5 végétation, 6 bâti, 1 non classé), leur
intensité et leur rang de retour. Coordonnées en mètres depuis (X0, Y0), rangées par PK croissant.
Rien n'est écrit dans le dépôt : le nuage fait plusieurs centaines de Mo.
"""
from __future__ import annotations

import functools
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import photos360 as p  # noqa: E402

LIDAR = Path(os.environ.get("LIDAR_BRUT", "/home/user/donnees/lidar"))
COULOIR = LIDAR / "couloir"
RAYON = 60.0
X0, Y0 = 919000.0, 6252000.0


@functools.lru_cache(maxsize=1)
def _masque():
    """Grille 1 m : PK de l'axe le plus proche si à moins de RAYON, sinon NaN."""
    from scipy.spatial import cKDTree
    pk, x, y, _ = p.axe()
    x0, y0 = np.floor(x.min() - RAYON - 2), np.floor(y.min() - RAYON - 2)
    nx, ny = int(x.max() - x0 + RAYON + 3), int(y.max() - y0 + RAYON + 3)
    t = cKDTree(np.column_stack([x, y]))
    gx, gy = np.meshgrid(x0 + np.arange(nx) + 0.5, y0 + np.arange(ny) + 0.5)
    d, i = t.query(np.column_stack([gx.ravel(), gy.ravel()]), distance_upper_bound=RAYON + 1)
    v = np.full(len(d), np.nan, np.float32); ok = np.isfinite(d); v[ok] = pk[i[ok]]
    return x0, y0, v.reshape(ny, nx)


def _dalle(f):
    import laspy
    x0, y0, m = _masque()
    out = []
    with laspy.open(f) as h:
        for c in h.chunk_iterator(3_000_000):
            x, y = np.asarray(c.x), np.asarray(c.y)
            i, j = (x - x0).astype(int), (y - y0).astype(int)
            ok = (i >= 0) & (j >= 0) & (i < m.shape[1]) & (j < m.shape[0])
            k = np.flatnonzero(ok); v = m[j[k], i[k]]; g = np.isfinite(v); k = k[g]
            if len(k):
                out.append((np.column_stack([x[k] - X0, y[k] - Y0, np.asarray(c.z)[k]]).astype(np.float32), v[g],
                            np.asarray(c.intensity)[k], np.asarray(c.classification)[k].astype(np.uint8),
                            np.asarray(c.return_number)[k].astype(np.uint8), np.asarray(c.number_of_returns)[k].astype(np.uint8),
                            np.asarray(c.scan_angle)[k].astype(np.int16), np.asarray(c.point_source_id)[k].astype(np.uint16)))
    return [np.concatenate(a) for a in zip(*out)] if out else None


NOMS = ("xyz", "pk", "intensite", "classe", "retour", "retours", "angle", "bande")


def extraire(process=4):
    t0 = time.time(); COULOIR.mkdir(exist_ok=True)
    F = sorted(LIDAR.glob("LHD_*.copc.laz"))
    with ProcessPoolExecutor(process) as ex:
        R = [r for r in ex.map(_dalle, F) if r]
    A = [np.concatenate(a) for a in zip(*R)]
    o = np.argsort(A[1], kind="stable")
    for n, a in zip(NOMS, A):
        np.save(COULOIR / f"{n}.npy", a[o])
    print(f"{len(o) / 1e6:.1f} M de points sur {len(F)} dalles, PK {A[1].min():.0f} à {A[1].max():.0f}, "
          f"classes {dict(zip(*[v.tolist() for v in np.unique(A[3], return_counts=True)]))}, {time.time() - t0:.0f} s")


@functools.lru_cache(maxsize=1)
def _tout():
    return {n: np.load(COULOIR / f"{n}.npy", mmap_mode="r") for n in NOMS}


def troncon(pk0, pk1):
    """Points dont le PK de l'axe est dans [pk0, pk1[ : dictionnaire de tableaux, coordonnées Lambert-93 (float64)."""
    A = _tout(); a, b = np.searchsorted(A["pk"], [pk0, pk1])
    D = {n: np.array(A[n][a:b]) for n in NOMS}
    D["xyz"] = D["xyz"].astype(np.float64) + [X0, Y0, 0]
    return D


def repere_route(xy, pas=0.25):
    """Points Lambert-93 -> (PK, écart à l'axe de relevé, > 0 à droite)."""
    import chaussee_photos as cp
    from scipy.spatial import cKDTree
    pk, x, y, _, nr = cp.axe()
    s = np.arange(pk[0], pk[-1] + pas / 2, pas)
    A = np.column_stack([np.interp(s, pk, x), np.interp(s, pk, y)])
    N = np.column_stack([np.interp(s, pk, nr[:, 0]), np.interp(s, pk, nr[:, 1])])
    _, i = cKDTree(A).query(xy, workers=2)
    d = xy - A[i]; n = N[i]
    return s[i] + d[:, 0] * -n[:, 1] + d[:, 1] * n[:, 0], (d * n).sum(1)


def bande_intensite(pk0, pk1, demi=7.0, res=0.1, sigma=0.12):
    """Intensité du sol LiDAR redressée le long de l'axe (gauche en haut) : l'enrobé y est sombre, l'herbe et la terre claires."""
    from scipy.ndimage import gaussian_filter
    D = troncon(pk0 - 15, pk1 + 15); k = np.isin(D["classe"], (2, 17))
    s, t = repere_route(D["xyz"][k, :2]); v = D["intensite"][k].astype(float)
    ok = (s >= pk0) & (s < pk1) & (np.abs(t) < demi); s, t, v = s[ok], t[ok], v[ok]
    n = (round(2 * demi / res), round((pk1 - pk0) / res))
    i = np.minimum(((t + demi) / res).astype(int), n[0] - 1); j = np.minimum(((s - pk0) / res).astype(int), n[1] - 1)
    a = np.zeros(n); b = np.zeros(n); np.add.at(a, (i, j), v); np.add.at(b, (i, j), 1.0)
    a, b = gaussian_filter(a, sigma / res), gaussian_filter(b, sigma / res)
    a2, b2 = gaussian_filter(a, 3), gaussian_filter(b, 3)
    return np.where(b > 0.02, a / np.maximum(b, 1e-9), a2 / np.maximum(b2, 1e-9))


if __name__ == "__main__":
    if sys.argv[1:2] == ["extraire"]:
        extraire(int(sys.argv[2]) if len(sys.argv) > 2 else 4)
