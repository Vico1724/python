"""Petits buissons du bord vus en vert sur les photos 360°, et qu'aucune plante du décor n'explique (28/12/2026).

Appelé par 10b_vegetation_reelle.py (sol) et 16_paquet_unreal.py (roche). Le laser date de juin 2021 et ne voit pas les plantes de moins de
35 cm ni celles qui ont poussé depuis ; les photos sont de septembre 2025. La carte sol_des_photos.npz donne, tous les 25 cm, la part de
feuillage vue par trois ou quatre photos prises de places différentes : là où elles sont presque toutes vertes, il y a une plante ; là où une
seule l'est, c'est une plante plus proche qui cache le sol. Une case déjà couverte par une plante du décor, ou située derrière elle, est laissée.
Photos : Région Sud, Panoramax, Etalab 2.0.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roche_lidar as rl  # noqa: E402
import sol_des_photos  # noqa: E402

PART, RAIDE = 0.60, 0.64                         # part de vert à partir de laquelle une plante est là ; au-delà de 50 degrés, c'est à la roche de la porter
T_MAX, T_MINI = 9.5, 0.20                        # m depuis le bord de l'enrobé (6 m jusqu'au 29/12 : la garrigue au-dessus des parois, basse, manquait et sortait en herbe : PK 3700 à droite)
PART_LOIN = (4.0, 7.0, 0.50)                     # de 4 à 7 m la part exigée descend à la moitié : les photos s'y recoupent moins bien
SANS = ("aire", "chemin", "parapet", "mur")


def _sol(X):
    """Altitude du sol (relevé laser de l'IGN, 50 cm) aux points X."""
    import rasterio
    from scipy.ndimage import map_coordinates
    with rasterio.open(Path(__file__).resolve().parents[1] / "data" / "raw" / "mnt_lidarhd_50cm.tif") as f:
        a, b = np.asarray(X).reshape(-1, 2).min(0) - 3, np.asarray(X).reshape(-1, 2).max(0) + 3; w = f.window(a[0], a[1], b[0], b[1]).round_offsets().round_lengths(); Z = f.read(1, window=w).astype(np.float32); T = f.window_transform(w)
    Z[Z < -100] = np.nan; q = np.asarray(X).reshape(-1, 2); return map_coordinates(Z, [(q[:, 1] - T.f) / T.e - 0.5, (q[:, 0] - T.c) / T.a - 0.5], order=1, mode="nearest").reshape(np.shape(X)[:-1])


def _caches(V, c, s, t, X, pb, B):
    """Cases du sol cachées à l'appareil (1,97 m au-dessus de l'axe) par une plante du décor, ou couvertes par elle : celles qui sont derrière et plus bas que son sommet.
    Jusqu'au 29/12 tout ce qui était derrière la première plante passait pour caché, même deux mètres plus haut, au-dessus d'une paroi."""
    pk, tp, b, _ = pb.au_bord(V["c"], B); k = np.flatnonzero(((tp < 0) == (c == "g")) & (V["base"] < 1.2) & (V["H"] > 0.45) & (b - V["R"] < T_MAX)); pf, L = B; A = np.stack([np.interp(s, pf, L["axe"][:, j]) for j in range(3)], 1)
    oeil = A[:, 2] + 1.97; z = _sol(X); demi = np.hypot(*(X[:, 0] - A[:, :2]).T) - t[0]; angle = (z - oeil[:, None]) / (demi[:, None] + t[None]); haut = np.full(angle.shape, -9.0, np.float32); dessous = np.zeros(angle.shape, bool); zp = _sol(V["c"][k]) if len(k) else np.zeros(0)
    for i, zi in zip(k, zp):
        r = 0.95 * V["R"][i] + 0.12; a, e = np.searchsorted(s, (pk[i] - r, pk[i] + r))
        if e <= a:
            continue
        demi_corde = np.sqrt(np.maximum(r * r - (s[a:e] - pk[i]) ** 2, 0.0)); j0 = np.clip(((b[i] - 0.9 * demi_corde - 0.15) / (t[1] - t[0])).astype(int), 0, len(t) - 1); j1 = np.clip(((b[i] + 0.9 * demi_corde) / (t[1] - t[0])).astype(int) + 1, 0, len(t))
        g = (zi + V["H"][i] - oeil[a:e]) / np.maximum(demi[a:e] + max(b[i], 0.1), 0.5); q = np.arange(a, e); haut[q, j0] = np.maximum(haut[q, j0], g)
        for col, u, w in zip(q, j0, j1):
            dessous[col, u:w] = True
    return dessous | (angle < np.maximum.accumulate(haut, 1))


def completer(V, lus, rng, pb, B):
    """Ajoute aux plantes V de l'étape 10b (dict de tableaux) les buissons vus sur les photos. Renvoie (V complété, bilan)."""
    from scipy.ndimage import distance_transform_edt, gaussian_filter, label
    from scipy.spatial import cKDTree

    import paquet_roche
    L = sol_des_photos.lire()
    if L is None:
        return V, {}
    BR = rl.rubans(); R, _ = rl.charger(); s = BR["s"]; case = sol_des_photos.CASE; bilan = {"vert_vu_m2": 0.0, "deja_explique_m2": 0.0, "buissons_ajoutes": 0}; neuf = []
    for c in "gd":
        E, N = BR[c][0], BR[c][1]; G = L[0][c]["vert"][:len(s)]; ok = np.isfinite(G); n = gaussian_filter(ok.astype(np.float32), 0.8); v = gaussian_filter(np.nan_to_num(G), 0.8) / np.maximum(n, 1e-3); t = (np.arange(G.shape[1]) + 0.5) * case
        e = lus[c]; pk = np.array([x[0] for x in e]); i0 = np.abs(pk[None] - s[:, None]).argmin(1) if len(s) * len(pk) < 5e7 else np.searchsorted((pk[1:] + pk[:-1]) / 2, s); sans = np.array([x[6] in SANS or (x[2] <= 0.12 and x[4] >= 0.6) for x in e])[i0]                 # pré : ses taches vertes sont de l'herbe rase, pas des buissons
        M = (v >= np.interp(t, PART_LOIN[:2], (PART, PART_LOIN[2]))[None]) & (n > 0.5) & (t[None] > T_MINI) & (t[None] < T_MAX) & ~sans[:, None]; bilan["vert_vu_m2"] += float(M.sum()) * case ** 2
        P, Q, _ = R[c]; nz = paquet_roche.normales(P, Q)[..., 2]; i, k = np.nonzero(Q & (nz < RAIDE)); u = ((P[i, k, :2] - E[i, :2]) * N[i]).sum(1); j = (u / case).astype(int); w = (j >= 0) & (j < G.shape[1]); raide = np.zeros(G.shape, bool); raide[i[w], j[w]] = True
        caches = _caches(V, c, s, t, E[:, None, :2] + N[:, None] * t[None, :, None], pb, B); bilan["deja_explique_m2"] += float((M & (caches | raide)).sum()) * case ** 2; M &= ~caches & ~raide; lab, m = label(M)
        if not m:
            continue
        aire = np.bincount(lab.ravel(), minlength=m + 1); M &= aire[lab] >= 4; large = case * distance_transform_edt(M); ii, kk = np.nonzero(M); X = E[ii, :2] + N[ii] * t[kk][:, None]; A = cKDTree(X); pris = np.zeros(len(X), bool)
        for q in np.argsort(-large[ii, kk] * (0.8 + 0.4 * rng.random(len(X)))):
            if pris[q]:
                continue
            r = float(np.clip(0.18 + 0.95 * large[ii[q], kk[q]], 0.24, 0.85)); pris[A.query_ball_point(X[q], 0.95 * r)] = True; H = float(np.clip(1.15 * r * rng.uniform(0.8, 1.35), 0.25, 1.1)); w = dict(e[i0[ii[q]]][5])
            if H < 0.65:
                w["garrigue"] = w.get("garrigue", 0.0) + 0.8 * max(sum(w.values()), 0.1)
            noms = list(w); p = np.array([w[x] for x in noms], float); g = noms[rng.choice(len(noms), p=p / p.sum())]; neuf.append((*(X[q] + rng.uniform(-0.08, 0.08, 2)), H, r, f"buisson_{g}" + ("_bas" if g == "caduc" else "")))
    m = len(neuf); bilan["buissons_ajoutes"] = m; bilan = {k: int(round(v)) for k, v in bilan.items()}
    if m:
        xy = np.array([a[:2] for a in neuf]); W = {"xy": xy, "c": xy.copy(), "H": np.array([a[2] for a in neuf]), "base": np.zeros(m), "R": np.array([a[3] for a in neuf]), "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": np.array([a[4] for a in neuf], dtype=object), "photo": np.zeros(m, bool), "forme": np.full(m, "", dtype=object)}
        V = {k: np.concatenate([V[k], W[k]]) for k in V}
    return V, bilan


def sur_la_roche(rng, hauteur_max=3.5):
    """Places des petites plantes accrochées aux parois : (positions Lambert-93, normales de la roche, rayon voulu), d'après la carte par rang."""
    if not sol_des_photos.FICHIER.exists():
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0)
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    from scipy.spatial import cKDTree

    import paquet_roche
    d = np.load(sol_des_photos.FICHIER); R, _ = rl.charger(); BR = rl.rubans(); S = [[], [], []]
    for c in "gd":
        A = d[f"roche_{c}_vert"]; ok = A < 255; n = gaussian_filter(ok.astype(np.float32), 0.7); v = gaussian_filter(np.where(ok, A / 100.0, 0.0), 0.7) / np.maximum(n, 1e-3); P, Q, _ = R[c]; m = min(A.shape[1], P.shape[1]); P = P[:len(A), :m]
        M = ok[:, :m] & (v[:, :m] >= PART) & (P[..., 2] - BR[c][0][:len(A), 2][:, None] < hauteur_max); large = 0.25 * distance_transform_edt(M); i, k = np.nonzero(M)
        if not len(i):
            continue
        X = P[i, k]; N = paquet_roche.normales(R[c][0], R[c][1])[i, k]; T = cKDTree(X); pris = np.zeros(len(X), bool)
        for q in np.argsort(-large[i, k] * (0.8 + 0.4 * rng.random(len(X)))):
            if pris[q]:
                continue
            r = float(np.clip(0.16 + 0.9 * large[i[q], k[q]], 0.2, 0.6)); pris[T.query_ball_point(X[q], 1.05 * r)] = True; S[0].append(X[q]); S[1].append(N[q]); S[2].append(r)
    return (np.array(S[0]).reshape(-1, 3), np.array(S[1]).reshape(-1, 3), np.array(S[2])) if S[0] else (np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0))
