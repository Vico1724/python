"""Chaque arbre et chaque buisson à moins de 55 m de la route, lus dans le nuage LiDAR brut (27/12/2026).

    python scripts/vegetation_lidar.py tuiles        # range le couloir par tuiles de 50 m (une fois, 10 s)
    python scripts/vegetation_lidar.py plantes       # segmente toutes les tuiles -> /home/user/donnees/lidar/plantes.npz (1 à 2 min)

Le nuage (46 points par m², vol de juin, feuilles sorties) montre la forme de chaque houppier, la hauteur de ses premières
branches et les buissons dessous. Méthode, par tuile :
  1. hauteur au-dessus du sol : points moins le sol (classes 2 et 17) lissé à 50 cm ;
  2. étage haut : carte des cimes à 25 cm, une cime par arbre (fenêtre qui grandit avec la hauteur, col d'au moins 60 cm),
     contours par ligne de partage des eaux ;
  3. base du houppier : premier vide de 75 cm en descendant depuis la cime (part des rayons arrêtés par tranche de 25 cm) ;
  4. étage bas : ce qui reste sous les houppiers et entre eux, même méthode, pour les buissons et les petits arbres ;
  5. tronc : colonne verticale de points sous la base du houppier.
Rien n'est écrit dans le dépôt ici : vegetation_reelle.py croise ces plantes avec les photos et écrit la table finale.
"""
from __future__ import annotations

import functools
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lidar_brut as lb  # noqa: E402

TUILE, MARGE = 50.0, 9.0
DOSSIER = lb.LIDAR / "tuiles"
SORTIE = lb.LIDAR / "plantes.npz"
R = 0.25                                                    # pas des cartes de hauteur (m)
NOMS = ("xyz", "classe", "intensite", "retour", "retours")
# étages : lissage (m), fenêtre autour d'une cime, col minimal, cime minimale, bas de la carte, part du sommet gardée, points et surface au moins
ETAGES = ((0.42, lambda H: 0.6 + 0.11 * H, lambda H: np.maximum(0.6, 0.06 * H), 2.6, 1.6, 0.38, 25, 0.8),
          (0.32, lambda H: 0.5 + 0.13 * H, lambda H: np.maximum(0.4, 0.08 * H), 1.0, 0.6, 0.35, 10, 0.4),
          (0.25, lambda H: 0.35 + 0.20 * H, lambda H: np.maximum(0.25, 0.12 * H), 0.4, 0.3, 0.35, 5, 0.2))
COL = ["x", "y", "z_sol", "h", "base", "rayon", "aire", "etage", "tx", "ty", "tronc", "n", "int_moy", "int_med", "int_p90", "part_1er", "part_seul", "densite",
       "aplati", "rugosite", "mi_haut", "allonge", "d_sol"]


def _numero(x, y):
    return (x // TUILE).astype(np.int32) * 1000 + (y // TUILE).astype(np.int32)


def tuiles():
    t0 = time.time(); DOSSIER.mkdir(exist_ok=True); A = {n: np.load(lb.COULOIR / f"{n}.npy", mmap_mode="r") for n in NOMS}
    k = _numero(np.asarray(A["xyz"][:, 0]), np.asarray(A["xyz"][:, 1])); o = np.argsort(k, kind="stable")
    for n in NOMS:
        np.save(DOSSIER / f"{n}.npy", np.asarray(A[n])[o])
    u, d, c = np.unique(k[o], return_index=True, return_counts=True); np.save(DOSSIER / "index.npy", np.column_stack([u, d, c]))
    print(f"{len(u)} tuiles, {len(o) / 1e6:.1f} M de points, {time.time() - t0:.0f} s")


@functools.lru_cache(maxsize=1)
def _table():
    return {int(a): (int(b), int(c)) for a, b, c in np.load(DOSSIER / "index.npy")}, {n: np.load(DOSSIER / f"{n}.npy", mmap_mode="r") for n in NOMS}


def charger(x0, y0, x1, y1):
    """Points d'un rectangle (mètres depuis lidar_brut.X0, Y0)."""
    T, A = _table(); out = {n: [] for n in NOMS}
    for i in range(int(x0 // TUILE), int(x1 // TUILE) + 1):
        for j in range(int(y0 // TUILE), int(y1 // TUILE) + 1):
            if i * 1000 + j not in T:
                continue
            a, c = T[i * 1000 + j]; P = np.asarray(A["xyz"][a:a + c]); k = (P[:, 0] >= x0) & (P[:, 0] < x1) & (P[:, 1] >= y0) & (P[:, 1] < y1)
            out["xyz"].append(P[k])
            for n in NOMS[1:]:
                out[n].append(np.asarray(A[n][a:a + c])[k])
    return {n: np.concatenate(v) for n, v in out.items()} if out["xyz"] else None


def sol(P, classe, x0, y0, nx, ny, pas=0.5):
    """Sol lissé (m) sur une grille de 50 cm, trous comblés de proche en proche."""
    from scipy.ndimage import gaussian_filter
    g = np.isin(classe, (2, 17)); i = np.minimum(((P[g, 1] - y0) / pas).astype(int), ny - 1); j = np.minimum(((P[g, 0] - x0) / pas).astype(int), nx - 1)
    S, N = np.zeros((ny, nx)), np.zeros((ny, nx)); np.add.at(S, (i, j), P[g, 2]); np.add.at(N, (i, j), 1.0)
    Z = np.full((ny, nx), np.nan)
    for s in (0.8, 2.0, 5.0, 15.0, 40.0):
        a, b = gaussian_filter(S, s, truncate=3), gaussian_filter(N, s, truncate=3); m = np.isnan(Z) & (b > 0.03 / s); Z[m] = a[m] / b[m]
    return np.where(np.isnan(Z), np.nanmean(Z), Z), N


def bilin(Z, u, v):
    u, v = np.clip(u, 0, Z.shape[1] - 1.001), np.clip(v, 0, Z.shape[0] - 1.001); i, j = v.astype(int), u.astype(int); a, b = v - i, u - j
    return Z[i, j] * (1 - a) * (1 - b) + Z[i, j + 1] * (1 - a) * b + Z[i + 1, j] * a * (1 - b) + Z[i + 1, j + 1] * a * b


def cimes(C, fenetre, col, hmin):
    """Cimes d'une carte de hauteur lissée : maximums locaux, du plus haut au plus bas ; un candidat trop près d'une cime déjà
    prise, ou relié à elle sans vrai col, n'est pas un arbre de plus."""
    from scipy.ndimage import maximum_filter
    I, J = np.nonzero((C == maximum_filter(C, size=3)) & (C >= hmin)); o = np.argsort(-C[I, J], kind="stable"); I, J = I[o], J[o]; H = C[I, J]
    pris = np.zeros((0, 3)); f = fenetre(H) / R
    for a, b, h, r in zip(I, J, H, f):
        if len(pris):
            d = np.hypot(pris[:, 0] - a, pris[:, 1] - b); k = np.flatnonzero(d < 2.2 * r)
            if len(k) and (d[k] < r).any():
                continue
            ok = True
            for q in k:
                t = np.linspace(0, 1, max(3, int(d[q]) + 1)); m = C[np.round(a + (pris[q, 0] - a) * t).astype(int), np.round(b + (pris[q, 1] - b) * t).astype(int)].min()
                if h - m < col(h):
                    ok = False; break
            if not ok:
                continue
        pris = np.vstack([pris, [a, b, h]])
    return pris


def _etage(P, h, ny, nx, x0, y0, sigma, fenetre, col, hmin, bas, part):
    """Segmente un étage : (carte lissée, numéro de plante par case, cimes)."""
    from scipy.ndimage import gaussian_filter, maximum_filter
    from skimage.segmentation import watershed
    i, j = ((P[:, 1] - y0) / R).astype(int), ((P[:, 0] - x0) / R).astype(int); C = np.zeros((ny, nx)); np.maximum.at(C, (i, j), h)
    M = np.where(C > 0, C, maximum_filter(C, size=3) * (gaussian_filter((C > 0).astype(float), 1.0) > 0.35)); L = gaussian_filter(M, sigma / R, truncate=3)
    T = cimes(L, fenetre, col, hmin)
    if not len(T):
        return M, np.zeros((ny, nx), int), T, (i, j)
    m = np.zeros((ny, nx), int); m[T[:, 0].astype(int), T[:, 1].astype(int)] = np.arange(1, len(T) + 1)
    S = watershed(-L, m, mask=M > bas); haut = np.r_[0.0, T[:, 2]]; S[M < part * haut[S]] = 0
    return M, S, T, (i, j)


def base_du_houppier(h, sommet, d_sol):
    """Hauteur des premières branches. Part des rayons arrêtés par tranche de 25 cm, lissée sur 1 m : on descend depuis la cime,
    et on s'arrête au premier creux (75 cm sous 0,8 %, ou sous 40 % de ce que le houppier arrêtait au-dessus)."""
    b = np.histogram(h, np.arange(0, sommet + 0.5, 0.25))[0].astype(float); tot = b + np.r_[0, np.cumsum(b)[:-1]] + d_sol; k4 = np.ones(4)
    p = np.convolve(b, k4, "same") / np.maximum(np.convolve(tot, k4, "same"), 1.0); k = len(b) - 1
    while k > 0 and b[k] < 1:
        k -= 1
    haut = k; base = k; vide = 0; m = 0.0
    while k >= 0:
        m = max(m, p[k])
        if haut - k < 4 or p[k] >= max(0.008, 0.40 * m):
            base = k; vide = 0
        else:
            vide += 1
            if vide >= 3:
                break
        k -= 1
    return base * 0.25


def traiter(t, detail=False):
    i0, j0 = t; X0, Y0 = i0 * TUILE - MARGE, j0 * TUILE - MARGE; W = TUILE + 2 * MARGE; D = charger(X0, Y0, X0 + W, Y0 + W)
    if D is None or len(D["xyz"]) < 200:
        return None
    P = D["xyz"].astype(float); c = D["classe"]; n2 = int(round(W / 0.5)); Z, N = sol(P, c, X0, Y0, n2, n2); n = int(round(W / R))
    h = P[:, 2] - bilin(Z, (P[:, 0] - X0) / 0.5 - 0.5, (P[:, 1] - Y0) / 0.5 - 0.5)
    v = (np.isin(c, (3, 4, 5)) & (h > 0.2) | (c == 1) & (h > 0.5)) & (h < 38); Pv, hv = P[v], h[v]; it = D["intensite"][v].astype(float); rn, nr = D["retour"][v], D["retours"][v]
    if len(Pv) < 50:
        return None
    nsol = np.zeros((n, n)); g = np.isin(c, (2, 17)) | (h <= 0.2); np.add.at(nsol, (np.minimum(((P[g, 1] - Y0) / R).astype(int), n - 1), np.minimum(((P[g, 0] - X0) / R).astype(int), n - 1)), 1)
    reste = np.ones(len(Pv), bool)
    L = []; num_final = np.zeros(len(Pv), int)
    # trois étages, du haut vers le bas : ce qui reste sous les premières branches d'un étage nourrit le suivant
    for e, (sigma, fen, col, hmin, bas, part, nmin, amin) in enumerate(ETAGES, 1):
        k = np.flatnonzero(reste & (hv > 0.25)); k = k[~_isoles(Pv[k], hv[k])] if e > 1 else k
        if len(k) < 20:
            break
        M, S, T, (i, j) = _etage(Pv[k], hv[k], n, n, X0, Y0, sigma, fen, col, hmin, bas, part)
        num = S[i, j]; o = np.argsort(num, kind="stable"); lim = np.searchsorted(num[o], np.arange(1, len(T) + 2))
        aire = np.bincount(S.ravel(), minlength=len(T) + 1); sols = np.bincount(S.ravel(), weights=nsol.ravel(), minlength=len(T) + 1)
        for q in range(len(T)):
            a = k[o[lim[q]:lim[q + 1]]]
            if len(a) < nmin or aire[q + 1] * R * R < amin:
                continue
            m = _mesure(Pv[a], hv[a], it[a], rn[a], nr[a], M, S == q + 1, aire[q + 1], sols[q + 1], e, X0, Y0, Z)
            if m[COL.index("h")] < 0.35:
                continue
            L.append(m); pris = a[hv[a] >= m[COL.index("base")] - 0.05]; reste[pris] = False; num_final[pris] = len(L)
    if not L:
        return None
    if detail:
        return np.array(L), Pv, hv, num_final
    L = np.array(L); x, y = L[:, 0], L[:, 1]; dans = (x >= i0 * TUILE) & (x < (i0 + 1) * TUILE) & (y >= j0 * TUILE) & (y < (j0 + 1) * TUILE)
    return L[dans]


def _isoles(P, h):
    """Points presque seuls dans leur voisinage de 60 cm : bruit, fils, branches mortes ; pas un buisson."""
    from scipy.spatial import cKDTree
    if len(P) < 5:
        return np.zeros(len(P), bool)
    t = cKDTree(np.column_stack([P[:, :2], h * 0.7])); return t.query(np.column_stack([P[:, :2], h * 0.7]), k=4)[0][:, 3] > 0.6


def _mesure(P, h, it, rn, nr, M, m, cases, d_sol, etage, X0, Y0, Z):
    top = float(np.percentile(h, 99.5)) if len(h) > 60 else float(h.max()); base = base_du_houppier(h, float(h.max()), d_sol) if top > 1.2 else 0.0
    H = h >= base; Q, hq = P[H], h[H]
    if len(Q) < 4:
        Q, hq = P, h
    w = np.clip(hq - base, 0.1, None); x, y = float(np.average(Q[:, 0], weights=w)), float(np.average(Q[:, 1], weights=w)); aire = cases * R * R
    # tronc : colonne étroite de points sous le houppier
    tx, ty, tr = x, y, 0.0; bas = (~H) & (h > 0.4)
    if base > 1.2 and bas.sum() >= 4:
        B = P[bas]; hb = np.minimum((h[bas] / 0.25).astype(int), 80); g = np.round(B[:, :2] / 0.2).astype(int); u, inv = np.unique(g, axis=0, return_inverse=True); inv = inv.ravel()
        occ = np.zeros((len(u), 81), bool); occ[inv, hb] = True; hauteurs = occ.sum(1)
        from scipy.spatial import cKDTree
        t = cKDTree(u); v = t.query_ball_point(u, 1.6); s = np.array([occ[a].any(0).sum() for a in v]) / max(base / 0.25 - 1.6, 1.0); f = np.array([len(a) for a in v]) / 9.0
        note = s - 0.45 * f - 0.05 * np.hypot(*(u * 0.2 - [x, y]).T); b = int(np.argmax(note))
        if s[b] >= 0.35:
            tx, ty = float(np.mean(B[np.isin(inv, v[b]), 0])), float(np.mean(B[np.isin(inv, v[b]), 1])); tr = float(s[b])
    c = np.cov(Q[:, :2].T) if len(Q) > 3 else np.eye(2); e = np.sqrt(np.maximum(np.linalg.eigvalsh(c), 1e-6)); prem = rn == 1; D = M[m]
    z = float(bilin(Z, np.array([(tx - X0) / 0.5 - 0.5]), np.array([(ty - Y0) / 0.5 - 0.5]))[0]); i1 = it[prem] if prem.sum() > 5 else it
    return [x, y, z, top, base, float(np.sqrt(aire / np.pi)), aire, etage, tx, ty, tr, len(P), float(i1.mean()), float(np.median(i1)), float(np.percentile(i1, 90)), float(prem.mean()),
            float((nr == 1).mean()), len(Q) / max(aire * max(top - base, 0.5), 0.1), float((top - base) / max(top, 0.1)), float(np.std(D) / max(top, 0.1)), float((np.median(hq) - base) / max(top - base, 0.3)),
            float(e[1] / e[0]), float(d_sol / max(aire, 0.1))]


def plantes(process=4):
    t0 = time.time(); T = [divmod(int(a), 1000) for a in _table()[0]]
    with ProcessPoolExecutor(process) as ex:
        L = [r for r in ex.map(traiter, T, chunksize=4) if r is not None and len(r)]
    A = np.concatenate(L); A[:, [0, 8]] += lb.X0; A[:, [1, 9]] += lb.Y0; np.savez_compressed(SORTIE, plantes=A.astype(np.float64), colonnes=np.array(COL))
    e = A[:, COL.index("etage")] == 1; h, b, r = (A[:, COL.index(k)] for k in ("h", "base", "rayon"))
    print(f"{len(A)} plantes ({e.sum()} à l'étage haut, {(~e).sum()} dessous) en {time.time() - t0:.0f} s ; arbres : hauteur {np.percentile(h[e], [10, 50, 90]).round(1)}, "
          f"première branche {np.percentile(b[e], [10, 50, 90]).round(1)}, rayon {np.percentile(r[e], [10, 50, 90]).round(1)} ; tronc vu {(A[e, COL.index('tronc')] > 0).mean():.0%} ; "
          f"dessous : hauteur {np.percentile(h[~e], [10, 50, 90]).round(1)}")


if __name__ == "__main__":
    {"tuiles": tuiles, "plantes": plantes}[sys.argv[1]]()
