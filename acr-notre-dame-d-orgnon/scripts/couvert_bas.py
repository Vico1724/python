"""Végétation basse des abords : garrigue, petits buissons et herbe haute, à leur vraie densité (27/12/2026).

    python scripts/couvert_bas.py releve      # dans le cloud : mesure sur le nuage LiDAR brut -> data/reference/couvert_bas.npz

Constat des comparaisons photo / rendu : les talus paraissaient nus comme du sable (PK 2200 et 4722 à gauche). Les photos y montrent de
petits buissons, de l'herbe sèche et des feuilles ; le tri des plantes du laser (vegetation_lidar.py) ne garde que les buissons bien
détachés. Ici, on mesure le couvert lui-même : de chaque côté de la route, par carreau de 50 cm et jusqu'à 20 m de l'enrobé, la part des
points du nuage arrêtés entre 18 cm et 1,8 m au-dessus du sol, et la hauteur de cette végétation.
  - 10b_vegetation_reelle.py appelle completer() : les carreaux couverts et encore vides reçoivent un buisson de la hauteur mesurée, de
    l'espèce lue sur les photos ; l'accotement fauché, les aires et les objets restent dégagés ;
  - là où les photos lisent de l'herbe haute, les carreaux couverts sont gardés pour 16 (herbes()), qui y pose des touffes.
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "data" / "reference" / "couvert_bas.npz"
HERBE = RACINE / "data" / "processed" / "herbe_haute.npz"
PAS, LARGE, H_MINI = 0.5, 20.0, 0.34            # m : carreau, largeur mesurée au-delà du bord de l'enrobé, plus petit buisson posé
PART_MINI = 0.28                                # part des points arrêtés à partir de laquelle un carreau est couvert


@functools.lru_cache(maxsize=1)
def ruban():
    """Centres des carreaux : PK final, et par côté positions (colonnes, rangs, 2), carreaux valables (pas repliés dans les virages)."""
    import roche_lidar as rl
    from scipy.spatial import cKDTree
    V = rl.rubans(); k = slice(None, None, round(PAS / rl.PAS)); s = V["s"][k]; t = np.arange(PAS / 2, LARGE, PAS); arbre = cKDTree(V["axe"]); out = {"s": s, "t": t}
    for c in "gd":
        E, N = V[c][0][k], V[c][1][k]; X = E[:, None, :2] + N[:, None] * t[None, :, None]; demi = np.linalg.norm(E[:, :2] - V["axe"][k], axis=1)[:, None]
        out[c] = (X, np.logical_and.accumulate(arbre.query(X.reshape(-1, 2))[0].reshape(X.shape[:2]) > 0.80 * (t[None] + demi) - 0.2, axis=1))
    return out


def releve(lot=200):
    """Part et hauteur du couvert bas, tirées du nuage brut."""
    import lidar_brut as lb
    import vegetation_lidar as vl
    R = ruban(); s = R["s"]; o = np.array([lb.X0, lb.Y0]); D = {}
    for c in "gd":
        A, H = np.full(R[c][1].shape, 255, np.uint8), np.zeros(R[c][1].shape, np.uint8)
        for a in range(0, len(s), lot):
            X = R[c][0][a:a + lot]; lo, hi = X.reshape(-1, 2).min(0) - 3, X.reshape(-1, 2).max(0) + 3; Q = vl.charger(*(lo - o), *(hi - o))
            if Q is None:
                continue
            P = Q["xyz"]; x0, y0 = np.floor(P[:, :2].min(0)); nx, ny = (np.ceil(P[:, :2].max(0)) - [x0, y0]).astype(int) * 2 + 2; Z, _ = vl.sol(P, Q["classe"], x0, y0, nx, ny, 0.5)
            h = P[:, 2] - vl.bilin(Z, (P[:, 0] - x0) / 0.5 - 0.5, (P[:, 1] - y0) / 0.5 - 0.5); i, j = ((P[:, 1] - y0) / PAS).astype(int), ((P[:, 0] - x0) / PAS).astype(int)
            n, m, hh = np.zeros((ny, nx)), np.zeros((ny, nx)), np.zeros((ny, nx)); k = (h > -0.6) & (h < 2.0); np.add.at(n, (i[k], j[k]), 1); q = (h > 0.18) & (h < 1.8); np.add.at(m, (i[q], j[q]), 1)
            np.add.at(hh, (i[q], j[q]), h[q] ** 4)                                     # hauteur : moyenne d'ordre 4, près du haut de la plante sans suivre un point isolé
            Y = X - o; ii, jj = np.clip(((Y[..., 1] - y0) / PAS).astype(int), 0, ny - 1), np.clip(((Y[..., 0] - x0) / PAS).astype(int), 0, nx - 1); N_, M_, H_ = n[ii, jj], m[ii, jj], hh[ii, jj]
            A[a:a + lot] = np.where(N_ >= 2, np.round(100 * M_ / np.maximum(N_, 1)), 255); H[a:a + lot] = np.clip(np.round((H_ / np.maximum(M_, 1)) ** 0.25 * 1.12 / 0.01), 0, 200)
        D[f"{c}_part"], D[f"{c}_haut_cm"] = A, H
    np.savez_compressed(FICHIER, pas=PAS, pk0=s[0], **D)
    for c in "gd":
        A, b = D[f"{c}_part"], R[c][1]; v = b & (A < 255); print(c, f"carreaux mesurés {v.mean():.2f}, couverts par bande de 2 m :", [round(float((A[:, k:k + 4][v[:, k:k + 4]] >= 100 * PART_MINI).mean()), 2) for k in range(0, 40, 4)], "hauteur médiane", round(float(np.median(D[f"{c}_haut_cm"][v & (A >= 100 * PART_MINI)])) / 100, 2), "m")


def charger():
    """{côté: (part 0-1 [nan : non mesuré], hauteur m)} sur le ruban, ou None."""
    if not FICHIER.exists():
        return None
    d = np.load(FICHIER); return {c: (np.where(d[f"{c}_part"] == 255, np.nan, d[f"{c}_part"] / 100.0), d[f"{c}_haut_cm"] / 100.0) for c in "gd"}


def _sans_vert(cote, s, t):
    """Vrai là où les photos de septembre 2025 montrent le sol ou la roche sans rien de vert (vert_des_photos.py) : le laser date de 2021."""
    import vert_des_photos
    from scipy.ndimage import uniform_filter
    L = vert_des_photos.lire()
    if L is None:
        return np.zeros(len(s), bool)
    G, pk0 = L; A = G[cote]; vu = np.isfinite(A).astype(np.float32); n = uniform_filter(vu, (5, 3), mode="nearest"); v = np.where(n > 0.25, uniform_filter(np.nan_to_num(A), (5, 3), mode="nearest") / np.maximum(n, 1e-6), np.nan)
    i, k = np.clip(np.round((s - pk0) / vert_des_photos.CASE).astype(int), 0, A.shape[0] - 1), (t / vert_des_photos.CASE).astype(int); return (k < A.shape[1]) & (v[i, np.minimum(k, A.shape[1] - 1)] < 0.12)


def completer(V, lus, rng):
    """Buissons à ajouter aux plantes V de l'étape 10b (dict de tableaux : c, R, base, H…), d'après le couvert mesuré et les espèces lues
    sur les photos (`lus`, 10b.bords_lus()). Écrit les carreaux d'herbe haute (HERBE). Renvoie (V complété, bilan)."""
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    from scipy.spatial import cKDTree
    C = charger()
    if C is None:
        return V, {}
    R = ruban(); s, t = R["s"], R["t"]; bilan = {"carreaux_couverts_m2": 0, "deja_couverts_m2": 0, "herbe_haute_m2": 0, "buissons_ajoutes": 0}; neuf, herbe = [], []
    bas = np.flatnonzero((V["base"] < 0.9) & (V["R"] > 0.15)); arbre = cKDTree(V["c"][bas]); rmax = float(V["R"][bas].max())
    for c, sg in (("g", -1), ("d", 1)):
        X, bon = R[c]; part, haut = C[c]; L = lus[c]; pk = np.array([e[0] for e in L]); larg = np.interp(s, pk, [e[1] for e in L]); i0 = np.abs(pk[None] - s[:, None]).argmin(1)
        # l'accotement est fauché (photos de septembre 2025) ; le laser, plus ancien, y voit encore de l'herbe de juin
        M = bon & (np.nan_to_num(part) >= PART_MINI) & (haut >= H_MINI) & (t[None] > np.maximum(larg - 0.2, 0.7)[:, None]); bilan["carreaux_couverts_m2"] += float(M.sum()) * PAS ** 2
        ii, kk = np.nonzero(M); P = X[ii, kk]; pris = np.zeros(len(P), bool)
        for q, vois in enumerate(arbre.query_ball_point(P, 0.92 * rmax)):                                             # déjà sous un buisson ou sous un arbre branchu jusqu'au sol
            if vois:
                w = bas[vois]; pris[q] = (np.hypot(*(V["c"][w] - P[q]).T) < 0.92 * V["R"][w]).any()
        bilan["deja_couverts_m2"] += float(pris.sum()) * PAS ** 2; aire = np.array([e[6] in ("aire", "chemin", "parapet", "mur") for e in L])[i0]; g_ = np.array([e[4] for e in L])[i0]
        plaque = gaussian_filter(rng.normal(size=M.shape), (3.0, 3.0)); plaque = plaque.argsort(axis=None).argsort().reshape(M.shape) / plaque.size                # herbe haute par plaques, selon la part lue
        est_herbe = (plaque[ii, kk] < np.clip(1.25 * g_[ii], 0, 0.95)) & (haut[ii, kk] < 1.25); libre = ~pris & ~est_herbe & ~(aire[ii] & (kk * PAS < 3.0)); brun = _sans_vert(c, s[ii], t[kk]); bilan["rien_de_vert_m2"] = bilan.get("rien_de_vert_m2", 0.0) + float((libre & brun).sum()) * PAS ** 2; libre &= ~brun
        k = est_herbe & ~pris; herbe.append(np.column_stack([P[k], haut[ii, kk][k]])); bilan["herbe_haute_m2"] += float(k.sum()) * PAS ** 2
        large = PAS * distance_transform_edt(M)[ii, kk]; h = haut[ii, kk]; A = cKDTree(P); ordre = np.flatnonzero(libre); ordre = ordre[np.argsort(-(large[ordre] + 0.5 * h[ordre]) * (0.75 + 0.5 * rng.random(len(ordre))))]; couvert = ~libre
        for q in ordre:
            if couvert[q]:
                continue
            v_ = A.query_ball_point(P[q], 1.05); seul = libre[v_].mean() if len(v_) > 2 else 0.0
            if rng.random() > 0.35 + 0.65 * seul:                                                                          # bord d'une touffe déjà posée
                continue
            r = float(np.clip(0.30 + 0.9 * large[q], 0.42, 0.42 + 0.55 * h[q])); couvert[A.query_ball_point(P[q], 1.0 * r)] = True; e = L[i0[ii[q]]]; w = dict(e[5]); H = float(np.clip(h[q] * rng.uniform(0.85, 1.1), H_MINI, 1.9))
            if H < 0.65:                                                                                               # petites plantes : garrigue d'abord
                w["garrigue"] = w.get("garrigue", 0.0) + 0.8 * sum(w.values())
            noms = list(w); v = np.array([w[n] for n in noms]); g = noms[rng.choice(len(noms), p=v / v.sum())]; neuf.append((*(P[q] + rng.uniform(-0.18, 0.18, 2)), H, r, f"buisson_{g}" + ("_bas" if g == "caduc" else "")))
    m = len(neuf); bilan["buissons_ajoutes"] = m; bilan = {k: int(round(v)) for k, v in bilan.items()}; q = np.vstack(herbe) if herbe else np.zeros((0, 3)); np.savez_compressed(HERBE, xy=q[:, :2], h=q[:, 2].astype(np.float32))
    if m:
        xy = np.array([a[:2] for a in neuf]); W = {"xy": xy, "c": xy.copy(), "H": np.array([a[2] for a in neuf]), "base": np.zeros(m), "R": np.array([a[3] for a in neuf]), "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": np.array([a[4] for a in neuf], dtype=object), "photo": np.zeros(m, bool), "forme": np.full(m, "", dtype=object)}
        V = {k: np.concatenate([V[k], W[k]]) for k in V}
    return V, bilan


def _pres_ras(X):
    """Points dans un pré : le laser y a mesuré le foin de juin 2021 ; les photos de septembre 2025 et la vidéo de novembre n'y montrent que de l'herbe rase."""
    import importlib
    import buissons_photos
    import plantes_du_bord as pb
    lus = importlib.import_module("10b_vegetation_reelle").bords_lus(); pk, t, _, _ = pb.au_bord(X, pb.bords()); out = np.zeros(len(X), bool)
    for c, m in (("g", t < 0), ("d", t >= 0)):
        e = lus[c]; p = np.array([x[0] for x in e]); pre = np.array([x[6] in buissons_photos.SANS or (x[2] <= 0.12 and x[4] >= 0.6) for x in e]); out[m] = pre[np.abs(p[None] - pk[m][:, None]).argmin(1)]
    return out


def herbes(rng, ecart=0.85):
    """Touffes d'herbe haute (16_paquet_unreal.py) : (positions L93, hauteurs m), une par carré de 85 cm de côté environ."""
    from scipy.spatial import cKDTree
    if not HERBE.exists():
        return np.zeros((0, 2)), np.zeros(0)
    d = np.load(HERBE); X, h = d["xy"], d["h"]; k = ~_pres_ras(X); X, h = X[k], np.minimum(h[k], 0.80); o = rng.permutation(len(X)); A = cKDTree(X); pris = np.zeros(len(X), bool); garde = []
    for i in o:
        if not pris[i]:
            garde.append(i); pris[A.query_ball_point(X[i], ecart)] = True
    return X[garde] + rng.uniform(-0.15, 0.15, (len(garde), 2)), h[garde]


if __name__ == "__main__":
    if "releve" in sys.argv[1:]:
        releve()
    else:
        print(__doc__)
