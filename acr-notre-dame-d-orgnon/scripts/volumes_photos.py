"""Volumes du premier plan vus par les photos 360° : où il y a une plante basse, où il n'y a rien (29/12/2026).

Pourquoi : à moins de 10 m de la route, ce que le pilote voit d'abord est entre le sol et 3 m de haut. Le laser aérien y voit mal (il est de 2021 et les
houppiers cachent le dessous). Les cartes de profondeur des photos (profondeur_photos.py) disent, pour chaque petit cube d'air du bord de la route,
si une photo voit À TRAVERS (rien là), si elle voit une SURFACE à cet endroit, ou si le cube est caché.

  python scripts/volumes_photos.py fondre [processus]   # cloud seulement, écrit hors du dépôt (cubes de 25 cm, jusqu'à 10 m du bord et 5 m de haut)
  python scripts/volumes_photos.py garder               # résumé par carreau de 50 cm -> data/reference/volumes_photos.npz, lu par 10b
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
CUBES = Path("/home/user/donnees/journaux/volumes.npz"); PAS, NT, NH = 0.25, 40, 20


def ruban():
    """Colonnes de 25 cm de côté : PK final, distance au bord, et par côté (positions (n, NT, 2), valable)."""
    import roche_lidar as rl
    from scipy.spatial import cKDTree
    V = rl.rubans(); k = slice(None, None, round(PAS / rl.PAS)); s = V["s"][k]; t = (np.arange(NT) + 0.5) * PAS; arbre = cKDTree(V["axe"]); out = {"s": s, "t": t}
    for c in "gd":
        E, N = V[c][0][k], V[c][1][k]; X = E[:, None, :2] + N[:, None] * t[None, :, None]; demi = np.linalg.norm(E[:, :2] - V["axe"][k], axis=1)[:, None]; out[c] = (X, np.logical_and.accumulate(arbre.query(X.reshape(-1, 2))[0].reshape(X.shape[:2]) > 0.80 * (t[None] + demi) - 0.2, axis=1))
    return out


def _lot(a):
    """Votes d'un lot de vues : (côté, indices des colonnes, libre, surface, caché)."""
    import chaussee_photos as cp
    import profondeur_photos as pp
    import troncs_profondeur as tr
    from scipy.spatial import cKDTree
    R = ruban(); C = cp.poses()[2]; mnt = cp._mnt(); h = (np.arange(NH) + 0.5) * PAS; out = []
    for c in "gd":
        X, bon = R[c]; Y = X[bon]; idx = np.flatnonzero(bon.ravel()); T = cKDTree(Y); I = [i for i, d in a if d == c]; S = {}
        for i in I:
            k = np.array(T.query_ball_point(C[i, :2], 10.5), int)
            f = pp.SORTIE / f"{i:04d}_{c}.npy"
            if not len(k) or not f.exists():
                continue
            D = np.load(f).astype(np.float32); m = tr.caler(i, c, D)
            if m is None or m[0] <= 0.5:
                continue
            Zp = m[0] / np.maximum(D - m[1], m[0] / 80) / tr.TROP; cap = np.radians(pp.cap(i, c)); v = Y[k] - C[i, :2]; z = v @ np.array([np.sin(cap), np.cos(cap)]); x = v @ np.array([np.cos(cap), -np.sin(cap)]); g = (z > 1.0) & (np.abs(x) < 1.36 * z); k, z, x = k[g], z[g], x[g]
            zs = mnt(Y[k, 0], Y[k, 1]); u = pp.W / 2 - 0.5 + pp.F * x / z; w = pp.H / 2 - 0.5 - pp.F * (zs[:, None] + h - C[i, 2]) / z[:, None]; e = 0.08 * pp.F / z; L = np.zeros((len(k), NH), np.int8); Q = np.zeros_like(L); n = np.zeros_like(L)
            for du, dw in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                a_, b_ = np.round(u + du * e).astype(int), np.round(w + dw * e[:, None]).astype(int); ok = (a_[:, None] >= 0) & (a_[:, None] < pp.W) & (b_ >= 0) & (b_ < pp.H); q = Zp[np.clip(b_, 0, pp.H - 1), np.clip(a_, 0, pp.W - 1)[:, None]]; n += ok; L += ok & (q > 1.18 * z[:, None] + 0.25); Q += ok & (np.abs(q - z[:, None]) < 0.10 * z[:, None] + 0.15)
            S[i] = (idx[k], ((n >= 4) & (L >= 4)), ((n >= 4) & (Q >= 2) & (L < 4)), ((n >= 4) & (Q < 2) & (L <= 1)))
        if S:
            u = np.unique(np.concatenate([q[0] for q in S.values()])); N = np.zeros((3, len(u), NH), np.uint8)
            for q in S.values():
                j = np.searchsorted(u, q[0])
                for e in range(3):
                    N[e, j] += q[1 + e].astype(np.uint8)
            out.append((c, u, N))
    return out


def fondre(fils=3, n=None):
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor
    import chaussee_photos as cp
    t = time.time(); n = n or len(cp.poses()[0]); L = [(i, c) for i in range(n) for c in "gd"]; lots = [L[k:k + 60] for k in range(0, len(L), 60)]; R = ruban(); forme = (len(R["s"]) * NT, NH); V = {c: np.zeros((3, *forme), np.uint8) for c in "gd"}
    with ProcessPoolExecutor(fils, mp_context=mp.get_context("spawn")) as ex:
        for r in ex.map(_lot, lots):
            for c, u, N in r:
                V[c][:, u] += N
    np.savez_compressed(CUBES, s=R["s"], **{f"{c}_{k}": V[c][j].reshape(len(R["s"]), NT, NH) for c in "gd" for j, k in enumerate(("libre", "surface", "cache"))}); print("cubes vus libres, surfaces :", [(c, int((V[c][0] > 0).sum()), int((V[c][1] > 0).sum())) for c in "gd"], round(time.time() - t), "s")


if __name__ == "__main__":
    if sys.argv[1:2] == ["fondre"]:
        fondre(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    else:
        print(__doc__)
