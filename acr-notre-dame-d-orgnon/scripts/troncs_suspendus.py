"""Bas de tronc suspendus : un arbre du jeu posé en l'air (étage de houppier, houppier porté par un bouquet de troncs) montre le bas nu de son propre tronc, coupé net.
Appelé par 10b_vegetation_reelle.py, après branches.py. Quand aucun de nos troncs ne passe à cet endroit pour le cacher, le modèle est échangé contre un arbre de la même essence,
feuillu jusqu'au pied, au même feuillage : même cime, même largeur, posé là où commençaient les feuilles (vu aux PK 602 et 1498 le 29/12/2026).
Même échange pour un arbre posé au sol d'après le laser seul, quand les photos voient du vide à la place de son tronc : le vrai tronc est ailleurs, le houppier reste."""
from __future__ import annotations

import math

import numpy as np

NU_M, ECART_M = 0.30, 0.20          # tronc nu visible à partir duquel on corrige ; écart permis entre son axe et le nôtre, en plus du rayon de notre tronc
VIDE, NU_SOL_M = 0.60, 0.80         # part de vide vue par les photos autour d'un tronc supposé ; longueur nue à partir de laquelle on le voit
FEUILLUS = {"AleppoPine": ("AleppoPine/SM_AleppoPine04", "AleppoPine/SM_AleppoPine06", "AleppoPine/SM_AleppoPine07"), "Blackmaple": ("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo03",),
            "Boxthorn": ("Boxthorn/SM_Boxthorn01", "Boxthorn/SM_Boxthorn02", "Boxthorn/SM_Boxthorn03")}


def _v(r, k):
    x = r.get(k); return float(x) if x not in (None, "", "nan") else 0.0


def _pied(r):
    """Pied du modèle (Lambert-93, altitude) et direction de son axe."""
    a, l = math.radians(-_v(r, "tangage_deg")), math.radians(_v(r, "lacet_deg")); u = np.array([math.sin(a) * math.cos(l), -math.sin(a) * math.sin(l), math.cos(a)])
    return np.array([_v(r, "x_l93") + _v(r, "decale_x_m"), _v(r, "y_l93") + _v(r, "decale_y_m"), _v(r, "z_sol_m")]) + u * _v(r, "rehausse_m"), u


def _dans_le_vide(C, K, r, nu_m):
    """Vrai si les photos (volumes_photos) voient surtout du vide de 0,75 à 3,2 m du sol, à 30 cm autour du pied."""
    k = K.query_ball_point((_v(r, "x_l93") + _v(r, "decale_x_m"), _v(r, "y_l93") + _v(r, "decale_y_m")), 0.30)
    if not k:
        return False
    E = C.E[k][:, 3:max(int(min(nu_m, 3.2) / 0.25), 4)]; return float((E == 1).mean()) > VIDE and float((E == 2).mean()) < 0.10


def corriger(F, arbres):
    """Modifie les lignes ; rend le bilan. F : plantes_du_bord.formes()."""
    from scipy.spatial import cKDTree
    import plantes_du_bord as pb
    import volumes_photos
    C = volumes_photos.lire(); Kv = None if C is None else cKDTree(C.xy)
    X, D = [], []
    for r in arbres:                                         # points de nos troncs, tous les 25 cm (chaque tronc d'un bouquet)
        t = r.get("tronc") or ""
        if t in pb.MODELES_DE_TRONC and not t.startswith("Cepee"):
            d = pb.MODELES_DE_TRONC[t]; h = np.arange(0.2, _v(r, "tronc_base_m") + d["long"] * _v(r, "tronc_echelle") + 0.3, 0.25)
            for q in pb.axes_des_troncs(r, h):
                X.append(np.array([_v(r, "x_l93"), _v(r, "y_l93"), _v(r, "z_sol_m")]) + np.column_stack([q, h])); D.append(np.full(len(h), 0.5 * (_v(r, "tronc_diam_m") or 0.2)))
    X, D = (np.concatenate(X), np.concatenate(D)) if X else (np.zeros((1, 3)), np.zeros(1)); K = cKDTree(X); bilan = {"bas_nus_en_l_air": 0, "caches_par_un_tronc": 0, "troncs_dans_le_vide": 0, "echanges": 0}
    for r in arbres:
        ch = r["maillage"] or ""; m = ch.rsplit("/", 1)[-1]
        if m not in F or abs(_v(r, "tangage_deg")) > 30:
            continue
        s = _v(r, "echelle"); H, R, nu = F[m][1] * s, float(np.max(F[m][2])) * s, F[m][3]
        if nu * H < NU_M:
            continue
        p, u = _pied(r)
        if _v(r, "rehausse_m") < 0.5:                          # posé au sol sur son propre tronc : corrigé seulement si le laser l'a supposé et que les photos voient du vide à sa place
            if Kv is None or r.get("detection") != "laser" or (r.get("tronc") or "") or nu * H < NU_SOL_M or _v(r, "bord_m") > 8 or not _dans_le_vide(C, Kv, r, nu * H):
                continue
            bilan["troncs_dans_le_vide"] += 1
        else:
            bilan["bas_nus_en_l_air"] += 1; q = p + u * (0.5 * nu * H); d, j = K.query(q, k=6, distance_upper_bound=2.0); ok = np.isfinite(d)
            if ok.any() and float((d[ok] - D[j[ok]]).min()) < ECART_M:
                bilan["caches_par_un_tronc"] += 1; continue
        g = next((k for k in FEUILLUS if k in m), None)
        if g is None:
            continue
        feu = (1 - nu) * H; choix = min(FEUILLUS[g], key=lambda c: abs(math.log((float(np.max(F[c.rsplit("/", 1)[1]][2])) / F[c.rsplit("/", 1)[1]][1]) / (R / feu)))); n = choix.rsplit("/", 1)[1]; hn, rn = F[n][1], float(np.max(F[n][2]))
        sn = min(feu / hn, 1.15 * R / rn); haut = nu * H + (feu - sn * hn) * 0.6                         # plus court que le feuillage remplacé : posé vers le haut, là où il se voit sur le ciel
        base = p + u * haut; rehausse = _v(r, "rehausse_m") + haut; pied = np.array([_v(r, "x_l93"), _v(r, "y_l93")]); dec = base[:2] - pied - u[:2] * rehausse
        r |= {"maillage": f"/Game/Foliage/Trees/{choix}", "echelle": f"{sn:.3f}", "rehausse_m": f"{rehausse:.2f}", "decale_x_m": f"{dec[0]:.2f}", "decale_y_m": f"{dec[1]:.2f}"}; bilan["echanges"] += 1
    return bilan
