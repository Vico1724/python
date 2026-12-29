# -*- coding: utf-8 -*-
"""Colonnes étroites du laser sous un grand houppier : tronc ou vrai petit arbre ? (29/12/2026).

Le découpage du nuage laser en arbres rend 1 700 « arbres » hauts de 2 à 7 m, larges de moins de 1,9 m, sous un houppier plus grand. Sur quinze découpes de photos tirées au
hasard, la moitié sont des troncs (l'écho du laser sur le fût), le reste du feuillage bas. Habillés de feuilles jusqu'au sol, ces troncs devenaient des érables miniatures devant
le sous-bois (îlot de l'épingle PK 5240, pont d'Orgnon). Ici :
- un tronc trouvé sur les photos est à moins de 80 cm : la colonne n'est que son écho, elle est ôtée ;
- colonne de points serrés autour d'un axe, à presque toutes les hauteurs : c'est un fût, posé comme un arbre mince qui monte dans le feuillage voisin ;
- sinon : petit arbre gardé, mais dont les feuilles ne descendent pas jusqu'au sol.

    python scripts/colonnes_laser.py relever       # lit le nuage brut (hors dépôt), écrit data/reference/colonnes_laser.csv, 10 s
"""
from __future__ import annotations

import csv
import gzip
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]; REF = ROOT / "data" / "reference"; sys.path[:0] = [str(ROOT / "scripts")]
FICHIER = REF / "colonnes_laser.csv"
SERRE, PLEIN = 0.20, 0.42                           # part des points à moins de 25 cm de l'axe, part des tranches de 25 cm occupées : au-dessus des deux, un fût


def _table():
    L = list(csv.DictReader(gzip.open(REF / "vegetation_reelle.csv.gz", "rt", encoding="utf-8"))); f = lambda k: np.array([float(r[k] or "nan") for r in L])  # noqa: E731
    X, P = np.column_stack([f("x_houppier"), f("y_houppier")]), np.column_stack([f("x_l93"), f("y_l93")]); return np.where(np.isfinite(X), X, P), f("hauteur_m"), f("base_m"), f("rayon_m"), f("bord_m"), np.array([r["source"] == "laser" for r in L])


def etroites(H, R):
    return (R <= 0.95) & (H >= 2.4) & (H <= 7.0) & (H / (2 * R) >= 1.6)


def couvertes(X, H, b, R, q):
    """{colonne: hauteur du plus haut houppier qui la couvre}."""
    from scipy.spatial import cKDTree
    G = np.flatnonzero(R > 1.2); T = cKDTree(X[G]); out = {}
    for i in np.flatnonzero(q):
        j = G[T.query_ball_point(X[i], 6.5)]; d = np.hypot(*(X[j] - X[i]).T); k = j[(d < 0.95 * R[j]) & (H[j] > H[i] + 1.2) & (b[j] > 0.35 * H[i])]
        if len(k):
            out[int(i)] = float(H[k].max())
    return out


def relever():
    import chaussee_photos as cp
    import lidar_brut as lb
    import vegetation_lidar as vl
    from scipy.spatial import cKDTree
    X, H, b, R, bord, laser = _table(); C = couvertes(X, H, b, R, etroites(H, R) & (bord < 15) & laser); K = np.array(sorted(C)); Z = cp._mnt()(X[K, 0], X[K, 1]); T, A = vl._table(); XY, cl = np.asarray(A["xyz"]), np.asarray(A["classe"]); arbres = {}; L = []; t = vl.TUILE

    def autour(x, y, r):
        I = []
        for i in range(int((x - r) // t), int((x + r) // t) + 1):
            for j in range(int((y - r) // t), int((y + r) // t) + 1):
                k = i * 1000 + j
                if k in T:
                    if k not in arbres:
                        a, n = T[k]; arbres[k] = (a, cKDTree(XY[a:a + n, :2]))
                    I += [arbres[k][0] + u for u in arbres[k][1].query_ball_point((x, y), r)]
        return np.array(I, int)
    for i, z0 in zip(K, Z):
        I = autour(*(X[i] - (lb.X0, lb.Y0)), 1.2); h = XY[I, 2] - z0; haut = min(H[i] + 0.1, 6.5); bas = max(0.5, b[i] - 0.2); Q = XY[I[(h > bas) & (h < haut) & (cl[I] != 2)]].astype(np.float64); part = plein = 0.0; m = X[i]
        if len(Q) >= 6:                             # axe : l'endroit le plus dense, puis une droite peu penchée
            n = np.array([len(v) for v in cKDTree(Q[:, :2]).query_ball_point(Q[:, :2], 0.22)]); o = Q[n.argmax(), :2]; d = np.hypot(*(Q[:, :2] - o).T); w = d < 0.35
            if w.sum() >= 5:
                zm = Q[w, 2].mean(); s = np.linalg.lstsq(np.column_stack([np.ones(w.sum()), Q[w, 2] - zm]), Q[w, :2], rcond=None)[0]; s[1] = np.clip(s[1], -0.35, 0.35); d = np.hypot(*(Q[:, :2] - s[0] - (Q[:, 2:3] - zm) * s[1]).T); o = s[0]
            pres = d < 0.25; part = float(pres.mean()); plein = len(np.unique(((Q[pres, 2] - z0) // 0.25).astype(int))) / max((haut - bas) / 0.25, 1); m = o + (lb.X0, lb.Y0)
        L.append([f"{X[i, 0]:.2f}", f"{X[i, 1]:.2f}", f"{H[i]:.1f}", f"{m[0]:.2f}", f"{m[1]:.2f}", len(Q), f"{part:.2f}", f"{plein:.2f}", f"{C[int(i)]:.1f}", "fut" if part >= SERRE and plein >= PLEIN else "arbre"])
    with open(FICHIER, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, lineterminator="\n"); w.writerow(["x_houppier", "y_houppier", "hauteur_m", "x_axe", "y_axe", "points", "part_serree", "tranches_pleines", "cime_m", "sorte"]); w.writerows(L)
    print(f"colonnes étroites sous un houppier : {len(L)}, dont {sum(r[-1] == 'fut' for r in L)} fûts")


def poser(V):
    """Colonnes de la table des plantes (10b) : échos de troncs ôtés, fûts, petits arbres au pied dégagé."""
    if not FICHIER.exists():
        return V, {}
    import plantes_du_bord as pb
    import troncs_photos
    from scipy.spatial import cKDTree
    L = list(csv.DictReader(open(FICHIER, encoding="utf-8"))); d, i = cKDTree(V["c"]).query([(float(r["x_houppier"]), float(r["y_houppier"])) for r in L]); P = troncs_photos.troncs(); T = cKDTree(P[:, :2]); garde = np.ones(len(V["H"]), bool); n = {"echos_de_troncs_otes": 0, "futs": 0, "petits_arbres_au_pied_degage": 0}
    for r, dd, k in zip(L, d, i):
        if dd > 0.03 or V["photo"][k] or abs(V["H"][k] - float(r["hauteur_m"])) > 0.15:
            continue
        a = np.array([float(r["x_axe"]), float(r["y_axe"])])
        if min(T.query(a)[0], T.query(V["c"][k])[0]) < 0.8:
            garde[k] = False; n["echos_de_troncs_otes"] += 1
        elif r["sorte"] == "fut":
            H = max(0.7 * float(r["cime_m"]), 3.6); V["xy"][k] = a; V["c"][k] = a; V["H"][k] = H; V["base"][k] = 0.62 * H; V["R"][k] = max(0.13 * H, 0.5); V["diam"][k] = 0.75 * float(pb.diametre(V["ess"][k], H)); V["etage"][k] = 2; n["futs"] += 1
        elif V["base"][k] < 0.35 * V["H"][k]:
            V["base"][k] = 0.35 * V["H"][k]; n["petits_arbres_au_pied_degage"] += 1
    return {a: v[garde] for a, v in V.items()}, n


if __name__ == "__main__":
    relever()
