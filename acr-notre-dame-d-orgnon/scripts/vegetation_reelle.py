"""Table des vraies plantes du bord de route : laser (place, taille, premières branches) et photos (essence, tronc) (27/12/2026).

    python scripts/vegetation_reelle.py          # -> data/reference/vegetation_reelle.csv.gz et vegetation_reelle.json (cloud seulement)

Entrées hors dépôt : plantes.npz (vegetation_lidar.py). Entrées du dépôt : releve_objets.csv (arbres lus sur les photos),
releve_bords/*.json (composition du bord tous les 10 à 15 m), photos aériennes couleur et infrarouge.
  1. chaque arbre vu en photo est attribué à la plante laser la plus proche : elle prend son essence, son pied et son diamètre ;
  2. l'essence des autres est reconnue d'après leur forme, l'intensité du laser, la couleur vue d'avion et la composition lue
     sur les photos voisines (forêt d'arbres de décision, contrôlée par tronçons entiers mis de côté) ;
  3. les arbres vus en photo mais fondus dans un voisin au laser sont ajoutés à leur place ;
  4. les buissons prennent une espèce tirée dans la composition lue sur les photos voisines.
Le PC n'a ni le nuage ni les photos : il lit la table. Étape suivante : 10b_vegetation_reelle.py.
"""
from __future__ import annotations

import collections
import csv
import gzip
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fusion_releves as fr  # noqa: E402
import pk_releve as pr  # noqa: E402
import vegetation_lidar as vl  # noqa: E402
from acr_geo import ROOT  # noqa: E402

REF = ROOT / "data" / "reference"
SORTIE = REF / "vegetation_reelle.csv.gz"
NOM = ["pin_alep", "chene_vert", "chene_blanc"]
RARES = {"olivier", "cypres", "genevrier", "erable", "frene", "autre:cedre", "autre:amandier", "autre:poirier", "pin_sylvestre", "autre:pecher", "figuier", "peuplier"}
# Espèces de buissons -> groupe rendu (scripts/plantes_du_bord.py) ; l'herbe et les lianes ne sont pas des buissons semés ici
BUISSONS = {"chene_vert": "persistant", "filaire": "persistant", "buis": "persistant", "genevrier": "genevrier", "chene_kermes": "persistant", "lentisque": "persistant",
            "arbousier": "persistant", "olivier": "persistant", "genet": "genet", "romarin": "garrigue", "thym": "garrigue", "ciste": "garrigue", "ronces": "ronces",
            "chene_blanc": "caduc", "frene": "caduc", "erable": "caduc"}
PROCHE_M, LOIN_M = 30.0, 58.0            # au-delà de PROCHE_M du bord : seulement les plantes d'au moins 2 m


def apparier(A, c, O, rejet=1.7):
    """{rang de l'arbre photo : rang de la plante laser}, un pour un, au moindre coût total.
    Un grand arbre penche vers la trouée de la route : son houppier peut être à plusieurs mètres de son pied, et le lecteur de la photo, qui ne voit
    pas la cime, sous-estime la hauteur. Le diamètre du tronc décide donc de la taille attendue (28/12 : un pin de 18 m du PK 143 avait été pris
    pour un petit voisin, et recevait un second tronc au ras de la route)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import min_weight_full_bipartite_matching
    xy, tr = A[:, [c["x"], c["y"]]], A[:, [c["tx"], c["ty"]]]; g = np.flatnonzero(A[:, c["h"]] > 2.2); T = cKDTree(xy[g]); L = []; n, m = len(O), len(A)
    for i, o in enumerate(O):
        q = np.array([float(o["x_l93"]), float(o["y_l93"])]); h = float(o["hauteur_m"] or "nan"); D = float(o["diametre_m"] or "nan"); parD = 30.0 if "pin" in o["essence"] else 26.0
        for j in T.query_ball_point(q, 8.0):
            k = g[j]; H, R = A[k, c["h"]], A[k, c["rayon"]]; e = np.hypot(*(xy[k] - q)) / (0.6 + 0.55 * R + 0.13 * H)
            if A[k, c["tronc"]] > 0:
                e = min(e, np.hypot(*(tr[k] - q)) / 1.2 + 0.1)
            if e > 1.25:
                continue
            e += (0.55 * abs(np.log(np.clip(parD * D, 3, 20) / H)) if np.isfinite(D) else 0.3) + (0.25 * abs(np.log(max(h, 1) / H)) if 1 < h < 25 else 0.15) + 0.2 * (A[k, c["etage"]] - 1)
            if e < rejet:
                L.append((i, k, e + 0.001))
    I, J, W = [a for a, _, _ in L] + list(range(n)), [b for _, b, _ in L] + [m + a for a in range(n)], [e for _, _, e in L] + [rejet] * n
    r, q = min_weight_full_bipartite_matching(coo_matrix((W, (I, J)), shape=(n, m + n)).tocsr()); return {int(a): int(b) for a, b in zip(r, q) if b < m}


def _disque(im, tf, x, y, r):
    n = np.arange(-3, 3.01, 0.4); u, v = (q.ravel() / 3 for q in np.meshgrid(n, n)); m = u ** 2 + v ** 2 <= 1; u, v = u[m], v[m]; r = np.minimum(r, 3.0)[:, None]
    j = np.clip(((x[:, None] + u * r - tf.c) / tf.a).astype(int), 0, im.shape[2] - 1); i = np.clip(((y[:, None] + v * r - tf.f) / tf.e).astype(int), 0, im.shape[1] - 1)
    q = im[:, i, j].astype(float); return q.mean(2).T, q.std(2).T


def variables(A, c, pk, t, b, L):
    import rasterio
    R = np.maximum(A[:, c["rayon"]] * 0.8, 0.8); V = []
    for f in ("ortho_20cm.tif", "ortho_irc_20cm.tif"):
        with rasterio.open(ROOT / "data" / "raw" / f) as s:
            V += list(_disque(s.read()[:3], s.transform, A[:, c["x"]], A[:, c["y"]], R))
    M1, S1, M2, S2 = V; F = compositions(L, "arbres", pk, t, NOM)
    forme = A[:, [c[k] for k in ("h", "base", "rayon", "int_moy", "int_med", "int_p90", "part_1er", "part_seul", "densite", "aplati", "rugosite", "mi_haut", "allonge", "d_sol", "etage")]]
    return np.column_stack([forme, A[:, c["rayon"]] / A[:, c["h"]], M1, S1, M2, S2, (M2[:, 0] - M2[:, 1]) / np.maximum(M2[:, 0] + M2[:, 1], 1), M1 / np.maximum(M1.sum(1), 1)[:, None], F, b])


def compositions(L, quoi, pk, t, noms):
    """Part de chaque espèce lue sur les photos, au PK et du côté de chaque plante."""
    s = pr.convertir([e["pk"] for e in L], "releve", "final"); o = np.argsort(s); out = np.zeros((len(pk), len(noms)))
    for cote, m in (("g", t < 0), ("d", t >= 0)):
        T = []
        for e in L:
            q = (e[cote].get(quoi) or {}).get("esp") or {}
            if isinstance(q, list):                                         # buissons : liste, la plus fréquente d'abord
                q = {k: 1.0 / (i + 1) for i, k in enumerate(q)}
            r = collections.Counter()
            for k, v in q.items():
                r[k if quoi == "arbres" else BUISSONS.get(k)] += v
            T.append([r.get(k, 0.0) / (sum(r.values()) or 1) for k in noms])
        T = np.array(T)[o]
        for k in range(len(noms)):
            out[m, k] = np.interp(pk[m], s[o], T[:, k])
    return out


def verts_ou_blancs(P, ess, su, aire, pk, t, b, L, pas=10.0, demi=11.0):
    """Chêne vert ou chêne blanc, à proportion de ce que l'œil lit sur les photos (29/12/2026).
    Prendre partout l'essence la plus probable donnait tout au plus nombreux : 29 % de chênes verts au lieu des 43 % lus, aucun au pont d'Orgnon au lieu d'un
    tiers. Par côté et tous les dix mètres, les arbres les plus « chêne vert » le deviennent jusqu'à la part lue (surface des houppiers) ; les pins, bien
    reconnus, et les arbres lus un par un (`su`) ne changent pas."""
    lu = compositions(L, "arbres", pk, t, NOM); g = t < 0; cote = np.log(P[:, 1] + 1e-3) - np.log(P[:, 2] + 1e-3); chene = np.isin(ess, NOM[1:]); out = ess.copy(); n = 0
    for sens in (True, False):
        for p0 in np.arange(-160.0, 6270.0, pas):
            v = np.flatnonzero((g == sens) & chene & (np.abs(pk - p0 - pas / 2) < demi) & (b < 25)); ici = np.flatnonzero((g == sens) & chene & ~su & (pk >= p0) & (pk < p0 + pas))
            if not len(ici):
                continue
            s = lu[ici][:, 1:].mean(0)
            if s.sum() < 0.05:
                continue
            part = s[0] / s.sum(); tot = part * aire[v].sum() - aire[v][su[v] & (ess[v] == NOM[1])].sum(); f = v[~su[v]]; f = f[np.argsort(-cote[f])]; c = np.cumsum(aire[f]) - 0.5 * aire[f]; k = int(np.searchsorted(c, tot))
            seuil = np.inf if k == 0 else -np.inf if k >= len(f) else 0.5 * (cote[f[k - 1]] + cote[f[k]]); e = np.where(cote[ici] > seuil, NOM[1], NOM[2]); n += int((e != out[ici]).sum()); out[ici] = e
    return out, n


def main():
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.model_selection import GroupKFold, cross_val_predict
    d = np.load(vl.SORTIE); A = d["plantes"]; c = {k: i for i, k in enumerate(d["colonnes"])}; B = fr.bords_finaux(); L = fr.lire()
    pk, t, b = fr.distance_au_bord(A[:, [c["x"], c["y"]]], B); k = (pk > -160) & (pk < 6270) & (b < LOIN_M) & ((b < PROCHE_M) | (A[:, c["h"]] >= 2.0)); A, pk, t, b = A[k], pk[k], t[k], b[k]
    O = [o for o in csv.DictReader(open(REF / "releve_objets.csv", encoding="utf-8")) if o["type"] == "arbre"]; pair = apparier(A, c, O)
    X = variables(A, c, pk, t, b, L); K = np.array(list(pair.values())); Y = np.array([NOM.index(O[i]["essence"]) if O[i]["essence"] in NOM else -1 for i in pair]); ok = Y >= 0
    cl = ExtraTreesClassifier(600, min_samples_leaf=2, class_weight="balanced", random_state=1, n_jobs=2); juste = cross_val_predict(cl, X[K[ok]], Y[ok], groups=(pk[K[ok]] // 60).astype(int), cv=GroupKFold(8)) == Y[ok]
    P = cl.fit(X[K[ok]], Y[ok]).predict_proba(X); ess = np.array([NOM[i] for i in P.argmax(1)], dtype=object); src = np.array(["laser"] * len(A), dtype=object); diam = np.full(len(A), np.nan); pied = A[:, [c["tx"], c["ty"]]].copy()
    vu = A[:, c["tronc"]] > 0; pied[~vu] = A[~vu][:, [c["x"], c["y"]]]
    # buissons (moins de 2,2 m, ou étage bas de moins de 3 m) : espèce tirée dans la composition lue sur les photos voisines
    G = ["persistant", "genevrier", "genet", "garrigue", "ronces", "caduc"]; F = compositions(L, "buis", pk, t, G); rng = np.random.default_rng(480); h = A[:, c["h"]]
    bas = (h < 2.2) | (A[:, c["etage"]] >= 2) & (h < 3.0)
    taille = np.column_stack([np.ones(len(A)), np.where(h < 3, 1, 0.3), np.where(h < 2.2, 1, 0.1), np.where(h < 1.3, 1.2, 0.05), np.where(h < 1.6, 1, 0.05), np.where(h > 0.8, 1, 0.4)])
    F = (F + 0.02 * np.array([1, 0.3, 0.3, 0.5, 0.1, 0.3])) * taille; F /= F.sum(1, keepdims=True); tir = (rng.random(len(A))[:, None] > np.cumsum(F, 1)).sum(1).clip(0, 5)
    ess[bas] = np.array([f"buisson_{g}" for g in G], dtype=object)[tir[bas]]
    # arbres lus sur les photos : essence, pied et diamètre
    for i, q in pair.items():
        e = O[i]["essence"]; src[q] = "photo+laser"; ess[q] = e if e in NOM or e in RARES else ess[q]
        p = np.array([float(O[i]["x_l93"]), float(O[i]["y_l93"])]); 
        if np.hypot(*(p - A[q, [c["x"], c["y"]]])) < 1.2 + 0.9 * A[q, c["rayon"]] + 0.16 * A[q, c["h"]] and O[i]["conf"] != "faible":
            pied[q] = p
        diam[q] = float(O[i]["diametre_m"] or "nan")
    ess, changes = verts_ou_blancs(P, ess, np.isin(np.arange(len(A)), [q for i, q in pair.items() if O[i]["essence"] in NOM or O[i]["essence"] in RARES]), A[:, c["rayon"]] ** 2, pk, t, b, L); print("chênes verts ou blancs d'après les parts lues :", changes, "changés")
    lignes = [dict(x=pied[q, 0], y=pied[q, 1], hauteur_m=h[q], base_m=min(A[q, c["base"]], 0.85 * h[q]), rayon_m=A[q, c["rayon"]], essence=ess[q], diametre_m=diam[q], etage=int(A[q, c["etage"]]), source=src[q],
                   xh=A[q, c["x"]], yh=A[q, c["y"]], sur=round(float(P[q].max()), 2)) for q in range(len(A))]
    # arbres vus en photo sans plante laser : ajoutés, hauteur de la photo bornée par la cime laser voisine
    T = cKDTree(A[:, [c["x"], c["y"]]]); ajoutes = 0
    for i, o in enumerate(O):
        if i in pair or o["conf"] == "faible":
            continue
        p = np.array([float(o["x_l93"]), float(o["y_l93"])]); q = T.query_ball_point(p, 4.0); cime = max([h[k] for k in q], default=0.0); H = float(o["hauteur_m"] or 0) or 0.8 * cime
        H = float(np.clip(H, 2.5, max(cime, 6.0)))
        lignes.append(dict(x=p[0], y=p[1], hauteur_m=H, base_m=0.35 * H, rayon_m=0.22 * H, essence=o["essence"] if o["essence"] in NOM or o["essence"] in RARES else "chene_vert",
                           diametre_m=float(o["diametre_m"] or "nan"), etage=2, source="photo", xh=p[0], yh=p[1], sur=1.0)); ajoutes += 1
    pk, t, b = fr.distance_au_bord(np.array([[r["x"], r["y"]] for r in lignes]), B)
    champs = ["x_l93", "y_l93", "hauteur_m", "base_m", "rayon_m", "essence", "diametre_m", "etage", "source", "sur", "x_houppier", "y_houppier", "pk_m", "ecart_axe_m", "bord_m"]
    with gzip.GzipFile(SORTIE, "wb", mtime=0) as brut:
        import io
        f = io.TextIOWrapper(brut, encoding="utf-8", newline=""); w = csv.writer(f, lineterminator="\n"); w.writerow(champs)
        for q in np.argsort(pk, kind="stable"):
            r = lignes[q]; w.writerow([f"{r['x']:.2f}", f"{r['y']:.2f}", f"{r['hauteur_m']:.2f}", f"{r['base_m']:.2f}", f"{r['rayon_m']:.2f}", r["essence"], "" if np.isnan(r["diametre_m"]) else f"{r['diametre_m']:.2f}", r["etage"], r["source"],
                                       r["sur"], f"{r['xh']:.2f}", f"{r['yh']:.2f}", f"{pk[q]:.1f}", f"{t[q]:.2f}", f"{b[q]:.2f}"])
        f.flush()
    n = collections.Counter(r["essence"] for r in lignes)
    bilan = {"plantes": len(lignes), "arbres_photo": len(O), "arbres_photo_retrouves_au_laser": len(pair), "arbres_photo_ajoutes": ajoutes, "exemples_pour_l_essence": int(ok.sum()),
             "essence_juste_en_controle_croise": round(float(juste.mean()), 3), "par_essence": dict(n.most_common()), "a_moins_de_15_m_du_bord": int((b < 15).sum())}
    (REF / "vegetation_reelle.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); print(json.dumps(bilan, ensure_ascii=False))


if __name__ == "__main__":
    main()
