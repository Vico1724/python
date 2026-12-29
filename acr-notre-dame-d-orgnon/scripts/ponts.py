"""Les trois vrais ponts de la spéciale : murs-parapets, arches, garde-corps (27/12/2026).

Pourquoi un module à part : l'étape 11 pose des parapets rectilignes collés au bord de la chaussée, d'après des PK et une
hauteur. Les ponts d'Orgnon et d'Angèle ont des murs courbes, à hauteur variable, qui descendent jusqu'au fond du ravin
(8 m) et que le pilote voit de côté dans le virage. Ici, chaque mur suit sa ligne relevée dans le nuage LiDAR brut et sur
les photos 360° (data/reference/ponts.json).

Trois usages :
  1. python scripts/ponts.py releve     (cloud seulement, nuage brut nécessaire) écrit data/reference/ponts.json ;
  2. terrain (étape 8, 08_modele_3d.py) : `bords_terrain(ch)` donne le trou du terrain sous chaque mur, le sol au pied
     intérieur (niveau de la route) et au pied extérieur (fond du ravin), et l'ouverture des arches ;
  3. décor et chocs (étape 11, 11_route_ouvrages.py) : `ajouter(...)` ajoute murs, voûtes, poteaux et lisses.

Repère des mesures : PK et écart t de data/reference/axe_de_releve.csv (t > 0 à droite dans le sens de la course). Tout est
aussi écrit en Lambert-93, pour ne pas dépendre de l'axe.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import REF  # noqa: E402

FICHIER = REF / "ponts.json"
PAS = 0.25                # m : pas des sections de mur
DANS_LE_MUR = 0.03        # m : le terrain entre de 3 cm sous le mur, de chaque côté
S_PAROI = 2.0             # m par répétition de texture (comme 11_route_ouvrages.py)

# --- relevé à la main (nuage brut au mètre, extrémités et détails sur les photos 360°) : PK, écart du milieu du mur, hauteur
#     du dessus au-dessus de l'axe de la chaussée
MURS = [
    {"pont": "Orgnon", "cote": "gauche", "epaisseur_m": 0.50, "matiere": "pont_enduit", "dessus": "pont_dessus", "usure_m": 0.012,
     "photos": "PK 106, 112, 118, 125, 131",
     "s": [109.6, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 122, 124, 126, 128, 130, 132, 134, 136, 138, 139.35],      # bout relu sur quatre photos (28/12) : au-delà, c'est un gros bloc et le poteau
     "t": [-3.25, -3.02, -2.95, -2.89, -2.80, -2.70, -2.62, -2.56, -2.49, -2.45, -2.43, -2.44, -2.50, -2.50, -2.54, -2.48, -2.44, -2.48, -2.54, -2.52, -2.55],
     "h": [.25, .28, .31, .36, .40, .41, .42, .45, .46, .48, .50, .53, .53, .52, .53, .54, .53, .50, .49, .49, .46]},
    {"pont": "Orgnon", "cote": "droite", "epaisseur_m": 0.50, "matiere": "pont_enduit", "dessus": "pont_dessus", "usure_m": 0.012,
     "photos": "PK 111, 112, 120, 136", "barbacanes_pk": [119.2, 122.4, 125.6, 128.8, 132.0, 135.2, 138.4, 141.6],
     "s": [116.6, 117.1, 117.5, 117.9, 118.3, 119, 120, 121, 122, 123, 124, 125, 126, 128, 130, 132, 134, 136, 138, 140, 142, 143.5],      # bout relu sur quatre photos (28/12) : au-delà, un bloc moussu
     "t": [3.36, 3.23, 3.14, 3.05, 2.99, 2.92, 2.85, 2.77, 2.71, 2.64, 2.58, 2.54, 2.52, 2.51, 2.46, 2.39, 2.32, 2.25, 2.23, 2.24, 2.21, 2.15],
     "h": [.04, .09, .20, .34, .41, .43, .44, .45, .46, .48, .49, .50, .51, .50, .50, .50, .50, .50, .50, .50, .45, .42]},
    {"pont": "Angèle", "cote": "gauche", "epaisseur_m": 0.50, "matiere": "pont_pierre", "dessus": "pont_dessus_clair", "usure_m": 0.015,
     "photos": "PK 1903, 1909, 1916, 1918", "neuf_jusqu_au_pk": 1912.6,
     # bout refait en béton : une dalle en pente de 1,75 m puis une dalle plate, plus étroites que le vieux mur (coins recoupés sur trois
     # photos à 3 cm près, 28/12 ; le nuage laser donne la même pente)
     "s": [1908.75, 1909.6, 1910.5, 1911.5, 1912.55, 1912.65, 1914, 1915, 1916, 1917, 1918, 1919, 1920, 1921, 1922, 1923, 1923.8, 1924.3, 1924.85],
     "t": [-2.53, -2.47, -2.415, -2.41, -2.42, -2.43, -2.53, -2.59, -2.64, -2.70, -2.73, -2.77, -2.81, -2.84, -2.89, -2.99, -3.09, -3.17, -3.26],
     "h": [.09, .28, .48, .48, .49, .50, .50, .52, .52, .52, .53, .52, .48, .45, .44, .42, .38, .31, .22],
     "epaisseurs": [[1908.75, 0.36], [1910.5, 0.39], [1912.55, 0.40], [1912.65, 0.50], [1924.85, 0.50]]},
    {"pont": "Angèle", "cote": "droite", "epaisseur_m": 0.50, "matiere": "pont_pierre", "dessus": "pont_dessus_clair", "usure_m": 0.015,
     "photos": "PK 1905, 1912, 1918",
     "s": [1910.2, 1911, 1912, 1913, 1914, 1915, 1916, 1917, 1918, 1919, 1920, 1921, 1922, 1923, 1923.6, 1924.0, 1924.6, 1925.15],
     "t": [2.72, 2.58, 2.44, 2.35, 2.30, 2.28, 2.27, 2.22, 2.12, 2.03, 1.98, 1.93, 1.88, 1.88, 1.92, 1.95, 2.00, 2.06],
     "h": [.53, .53, .50, .49, .50, .52, .52, .54, .54, .53, .51, .49, .47, .47, .46, .41, .37, .33]},
    # troisième pont : bordure de béton de 25 cm de large et 12 cm de haut, poteaux et lisses au-dessus
    {"pont": "Peyruis", "cote": "gauche", "epaisseur_m": 0.26, "matiere": "pont_beton", "dessus": "pont_beton", "usure_m": 0.006,
     "photos": "PK 3150, 3155, 3166",
     "s": [3155.6, 3156.68, 3159.36, 3162.13, 3163.2], "t": [-4.20, -4.02, -3.54, -3.12, -2.98], "h": [.10, .11, .10, .09, .08],
     "poteaux": [[3156.68, -4.02, 0.81], [3159.36, -3.54, 0.68], [3162.13, -3.12, 0.52]]},
    {"pont": "Peyruis", "cote": "droite", "epaisseur_m": 0.26, "matiere": "pont_beton", "dessus": "pont_beton", "usure_m": 0.006,
     "photos": "PK 3150, 3155, 3166",
     "s": [3154.1, 3155.14, 3157.9, 3160.70, 3161.8], "t": [1.52, 1.66, 2.10, 2.52, 2.68], "h": [.10, .11, .10, .10, .09],
     "poteaux": [[3155.14, 1.66, 0.90], [3157.9, 2.10, 0.80], [3160.70, 2.52, 0.71]]},
]
# Arches : ouverture au droit du fond du ravin (nuage brut), cintre en demi-cercle ; naissance et clé supposées.
ARCHES = {"Orgnon": {"pk": [126.2, 131.8], "naissance_m": -4.6}, "Angèle": {"pk": [1915.2, 1919.6], "naissance_m": -3.6},
          "Peyruis": {"pk": [3157.0, 3160.0], "naissance_m": -2.3}}
POTEAU = {"cote_m": 0.25, "lisses_m": [0.22, 0.47, 0.72], "diametre_m": 0.06}      # hauteurs des lisses en part de 1 m, ramenées au poteau


# --- relevé -------------------------------------------------------------------------
def releve():
    """Complète les mesures (pied extérieur dans le nuage brut, coordonnées Lambert-93) et écrit data/reference/ponts.json."""
    import chaussee_photos as cp
    import lidar_brut as lb
    from scipy.interpolate import PchipInterpolator
    from scipy.ndimage import gaussian_filter1d, median_filter
    import pk_releve as pr
    K = np.arange(-119.0, 6160.0, 0.5); Z = pr.z_route(K)                    # altitude de la chaussée finale, par PK de relevé
    zroute = lambda q: np.interp(q, K, Z)                                    # noqa: E731
    murs = []
    for m in MURS:
        S = np.array(m["s"], float)
        s = np.unique(np.round(np.append(np.arange(S[0], S[-1], PAS), S[-1]), 3))
        t, h = PchipInterpolator(S, m["t"])(s), PchipInterpolator(S, m["h"])(s)
        sg = -1.0 if m["cote"] == "gauche" else 1.0
        E_ = np.array(m.get("epaisseurs", [[S[0], m["epaisseur_m"]]]), float); demi = np.interp(s, E_[:, 0], E_[:, 1]) / 2
        ext = sg * t + demi
        D = lb.troncon(S[0] - 3, S[-1] + 3); P = D["xyz"]; ps, pt = lb.repere_route(P[:, :2])
        z0 = zroute(ps); dh = P[:, 2] - z0; q = sg * pt - np.interp(ps, s, ext)
        pied = np.full(len(s), np.nan)
        for i, k in enumerate(s):
            for larg in (0.6, 1.0, 1.6):                                  # le sol le plus proche du mur, à défaut un peu plus loin
                v = dh[(np.abs(ps - k) < 0.6) & (q > 0.03) & (q < larg) & (D["classe"] == 2) & (dh < 0.3)]
                if len(v) >= 4:
                    pied[i] = np.percentile(v, 15); break
                w = dh[(np.abs(ps - k) < 0.8) & (q > 0.03) & (q < larg + 0.4) & (dh < 0.5)]   # sous les buissons : le bas du nuage
                if len(w) >= 12:
                    pied[i] = np.percentile(w, 4); break
        ok = np.isfinite(pied)
        pied = np.interp(s, s[ok], pied[ok])
        pied = np.minimum(gaussian_filter1d(median_filter(pied, 5, mode="nearest"), 1.2, mode="nearest"), -0.03)
        x, y = cp.sur_axe(s, t); xi, yi = cp.sur_axe(s, t - sg * demi); xe, ye = cp.sur_axe(s, t + sg * demi)
        za = zroute(s)
        r = {k: m[k] for k in ("pont", "cote", "epaisseur_m", "matiere", "dessus", "usure_m", "photos") if k in m}
        for k in ("barbacanes_pk", "neuf_jusqu_au_pk"):
            if k in m:
                r[k] = m[k]
        r["points"] = {"pk": s.round(2).tolist(), "t_milieu": t.round(3).tolist(), "x": np.round(x, 3).tolist(), "y": np.round(y, 3).tolist(),
                       "x_int": np.round(xi, 3).tolist(), "y_int": np.round(yi, 3).tolist(), "x_ext": np.round(xe, 3).tolist(), "y_ext": np.round(ye, 3).tolist(),
                       "z_dessus": np.round(za + h, 3).tolist(), "z_pied_ext": np.round(za + pied, 3).tolist()}
        if "epaisseurs" in m:
            r["points"]["demi"] = np.round(demi, 3).tolist()
        if "poteaux" in m:
            r["poteaux"] = []
            for k, tt, hh in m["poteaux"]:
                px, py = cp.sur_axe(np.array([k]), np.array([tt]))
                r["poteaux"].append({"pk": k, "t": tt, "x": round(float(px[0]), 3), "y": round(float(py[0]), 3),
                                     "z_dessus": round(float(zroute(k) + hh), 3)})
        murs.append(r)
        print(f"{m['pont']} {m['cote']} : PK {S[0]}-{S[-1]}, dessus {h.min():.2f} à {h.max():.2f} m, pied extérieur {pied.min():.2f} à {pied.max():.2f} m")
    arches = []
    for nom, a in ARCHES.items():
        z = zroute(np.mean(a["pk"]))
        arches.append({"pont": nom, "pk": a["pk"], "z_naissance": round(float(z + a["naissance_m"]), 3),
                       "z_cle": round(float(z + a["naissance_m"] + (a["pk"][1] - a["pk"][0]) / 2), 3)})
    FICHIER.write_text(json.dumps({
        "note": "Les trois vrais ponts, écrits par scripts/ponts.py releve (27/12/2026). Lignes et hauteurs des murs : nuage LiDAR brut IGN, au mètre ; "
                "extrémités, chaperons, barbacanes, poteaux et lisses : photos 360° (Région Sud, Panoramax, Etalab 2.0), PK des photos dans « photos ». "
                "Pied extérieur : points « sol » du nuage brut contre le mur. Ouverture des arches : au droit du fond du ravin ; hauteur du cintre SUPPOSÉE "
                "(elle ne se voit pas de la route). PK et t : repère de data/reference/axe_de_releve.csv ; le reste en Lambert-93 / IGN69.",
        "poteaux_et_lisses": POTEAU, "murs": murs, "arches": arches}, ensure_ascii=False, indent=1), encoding="utf-8")
    return murs


def charge():
    if not FICHIER.exists():
        return None
    d = json.loads(FICHIER.read_text(encoding="utf-8"))
    for m in d["murs"]:
        p = m["p"] = {k: np.array(v, float) for k, v in m["points"].items()}
        n = np.column_stack([p["x_ext"] - p["x_int"], p["y_ext"] - p["y_int"]]); m["n"] = n / np.linalg.norm(n, axis=1, keepdims=True)   # vers l'extérieur
        m["arche"] = next((a for a in d["arches"] if a["pont"] == m["pont"]), None)
        p.setdefault("demi", np.full(len(p["pk"]), m["epaisseur_m"] / 2))                  # demi-épaisseur, point par point
    return d


# --- bords de chaussée ----------------------------------------------------------------
def caler_bords(s, B):
    """Bord de l'enrobé contre les murs (repère de relevé) : là où il finit à moins de 30 cm du mur, ou le dépasse, il s'arrête
    3 cm dans le mur ; à plus de 60 cm, il reste où il est mesuré (le sol fait la bande entre les deux)."""
    d = charge()
    sur = np.zeros(len(s), bool)
    for m in (d or {"murs": []})["murs"]:
        c, sg = (0, -1.0) if m["cote"] == "gauche" else (1, 1.0)
        p = m["p"]; dans = (s >= p["pk"][0] - 1.5) & (s <= p["pk"][-1] + 1.5)
        f = sg * np.interp(s, p["pk"], p["t_milieu"]) - np.interp(s, p["pk"], p["demi"])
        ecart = f - sg * B[:, c]
        w = np.clip((0.60 - ecart) / 0.30, 0, 1); bout = np.clip(np.minimum(s - p["pk"][0] + 1.5, p["pk"][-1] + 1.5 - s) / 1.5, 0, 1)
        B[:, c] = np.where(dans, B[:, c] + sg * w * bout * (ecart + DANS_LE_MUR), B[:, c]); sur |= dans
    return B, sur


def coller_bords(L):
    """Dernière retouche de la chaussée (07c) : le bord entre de 3 cm dans le mur là où il en est à moins de 25 cm, et
    partout au droit de l'arche, où il n'y a pas de sol sous la bande. `L` : lignes de chaussee_precise.csv, modifiées."""
    d = charge()
    if d is None:
        return 0
    pk = np.array([float(r["pk_m"]) for r in L]); ch = {"pk": pk, "A": np.array([[float(r["x_axe"]), float(r["y_axe"])] for r in L])}
    touche = np.zeros(len(L), bool)
    for m in d["murs"]:
        c = m["cote"]; p = m["p"]; s = _pk_final(ch, m); i = np.flatnonzero((pk >= s[0]) & (pk <= s[-1]))
        E = np.array([[float(L[j][f"{a}_{c}"]) for a in "xyz"] for j in i]); A = np.array([[float(L[j][f"{a}_axe"]) for a in "xyz"] for j in i])
        f = np.column_stack([np.interp(pk[i], s, p[k]) for k in ("x_int", "y_int")]); n = np.column_stack([np.interp(pk[i], s, m["n"][:, k]) for k in (0, 1)])
        gap = ((f - E[:, :2]) * n).sum(1); w = np.clip((0.50 - gap) / 0.25, 0, 1)
        a = m["arche"]
        if a:
            q = np.interp(pk[i], s, p["pk"]); w = np.maximum(w, np.clip(np.minimum(q - a["pk"][0] + 2.5, a["pk"][1] + 2.5 - q) / 1.5, 0, 1))
        bout = np.clip(np.minimum(pk[i] - s[0], s[-1] - pk[i]) / 2.0, 0, 1); d_ = w * bout * (gap + DANS_LE_MUR)
        suite = (np.maximum(d_, 0)[None] - 0.07 * np.abs(pk[i][:, None] - pk[i][None])).max(1); d_ = np.where(d_ >= 0, np.minimum(np.maximum(d_, suite), np.maximum(gap + DANS_LE_MUR, d_)), d_)      # sept mètres pour 50 cm : pas de décrochement du bord à l'entrée de l'arche
        larg = np.linalg.norm(E[:, :2] - A[:, :2], axis=1); pente = (E[:, 2] - A[:, 2]) / larg
        for j, dd, nn, z in zip(i, d_, n, E[:, 2] + d_ * pente):
            if abs(dd) > 0.005:
                L[j][f"x_{c}"], L[j][f"y_{c}"], L[j][f"z_{c}"] = round(float(L[j][f"x_{c}"]) + dd * nn[0], 3), round(float(L[j][f"y_{c}"]) + dd * nn[1], 3), round(float(z), 3); touche[j] = True
                g, e = (np.array([float(L[j][f"{a}_{k}"]) for a in "xy"]) for k in ("gauche", "droite")); L[j]["largeur_m"] = round(float(np.linalg.norm(g - e)), 2)
    return int(touche.sum())


# --- terrain (étape 8) ------------------------------------------------------------------
def rangs_de_pont(ch):
    """Rangs de la chaussée portés par ces ponts : l'étape 8 n'y fait plus de tablier (le mur et la voûte portent tout)."""
    d = charge(); out = np.zeros(len(ch["pk"]), bool)
    for m in (d or {"murs": []})["murs"]:
        s = _pk_final(ch, m); out |= (ch["pk"] >= s[0] - 8) & (ch["pk"] <= s[-1] + 8)
    return out


def _pk_final(ch, m):
    """PK du mur sur l'axe final (à quelques centimètres du repère de relevé)."""
    from scipy.spatial import cKDTree
    A = ch["A"][:, :2]; seg = np.arange(ch["pk"][0], ch["pk"][-1], 0.05)
    q = np.column_stack([np.interp(seg, ch["pk"], A[:, k]) for k in (0, 1)])
    return seg[cKDTree(q).query(np.column_stack([m["p"]["x"], m["p"]["y"]]))[1]]


def bords_terrain(ch):
    """Ce que l'étape 8 doit savoir : trous sous les murs, ouvertures des arches, sommets au pied des murs, rangs de bord à ôter."""
    import shapely
    from shapely.geometry import Polygon
    d = charge()
    if d is None:
        return None
    pk = ch["pk"]; trous, ouvertures, V = [], [], []
    oter = {"gauche": np.zeros(len(pk), bool), "droite": np.zeros(len(pk), bool)}
    lignes = {}
    for m in d["murs"]:
        p, n = m["p"], m["n"]; s = _pk_final(ch, m); E = ch["G" if m["cote"] == "gauche" else "D"]
        Ei = np.column_stack([np.interp(s, pk, E[:, k]) for k in range(3)])
        inte, ext = np.column_stack([p["x_int"], p["y_int"]]), np.column_stack([p["x_ext"], p["y_ext"]])
        gap = ((inte - Ei[:, :2]) * n).sum(1)                                # distance bord d'enrobé -> face intérieure
        libre = gap > 0.06                                                 # il y a du sol entre la route et le mur
        a_in = np.where(libre[:, None], inte + DANS_LE_MUR * n, Ei[:, :2] - 0.25 * n)
        a_ex = ext - DANS_LE_MUR * n
        trous.append(shapely.make_valid(Polygon(np.vstack([a_in, a_ex[::-1]]))))
        k = np.unique(np.append(np.arange(0, len(s), 2), len(s) - 1))         # un sommet tous les 50 cm
        arche = m["arche"]; ouvert = (p["pk"] > arche["pk"][0]) & (p["pk"] < arche["pk"][1]) if arche else np.zeros(len(s), bool)
        V.append(np.column_stack([a_ex[k], p["z_pied_ext"][k]]))
        kk = k[libre[k] & ~ouvert[k]]
        V.append(np.column_stack([a_in[kk], Ei[kk, 2] - 0.02]))
        lignes[(m["pont"], m["cote"])] = (p["pk"], a_ex, s)
        if arche:
            oter[m["cote"]] |= (pk > np.interp(arche["pk"][0], p["pk"], s)) & (pk < np.interp(arche["pk"][1], p["pk"], s))
    for a in d["arches"]:
        (kg, g, _), (kd, dr, _) = lignes[(a["pont"], "gauche")], lignes[(a["pont"], "droite")]
        s = np.arange(a["pk"][0], a["pk"][1] + 1e-6, 0.25)
        L = lambda k, q: np.column_stack([np.interp(s, k, q[:, j]) for j in (0, 1)])               # noqa: E731
        ouvertures.append(Polygon(np.vstack([L(kg, g), L(kd, dr)[::-1]])).buffer(0))
    return {"trous": trous, "ouvertures": ouvertures, "sommets": np.vstack(V), "oter": oter}


def sous_les_murs(ch, bout=0.4, dehors=0.10, creux=0.02):
    """Sol physique sous chaque mur de pont (étape 9), en Lambert-93 : [(sommets, triangles)], normales vers le haut.
    Le terrain est ouvert sous les murs ; sans cette bande, le sol physique aurait un trou de 40 cm au pied du parapet."""
    d = charge()
    if d is None:
        return []
    pk = ch["pk"]; out = []
    for m in d["murs"]:
        p, n = m["p"], m["n"]; s = _pk_final(ch, m); E = ch["G" if m["cote"] == "gauche" else "D"]
        Ei = np.column_stack([np.interp(s, pk, E[:, k]) for k in range(3)]); ext = np.column_stack([p["x_ext"], p["y_ext"]]) + dehors * n
        z = Ei[:, 2] - creux; a, b = np.column_stack([Ei[:, :2] - 0.25 * n, z]), np.column_stack([ext, z])
        for q in (0, -1):                                    # 40 cm de plus à chaque bout (`bout`) : le terrain s'arrête au ras du mur
            u = b[q] - b[q + 1 if q == 0 else q - 1]; u = bout * u / max(np.linalg.norm(u[:2]), 1e-6)
            a, b = (np.vstack([a[:1] + u, a]), np.vstack([b[:1] + u, b])) if q == 0 else (np.vstack([a, a[-1:] + u]), np.vstack([b, b[-1:] + u]))
        k = len(a); pos = np.vstack([a, b]); i = np.arange(k - 1)
        tri = np.concatenate([np.column_stack([i, k + i, k + i + 1]), np.column_stack([i, k + i + 1, i + 1])])
        haut = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])[:, 2] < 0; tri[haut] = tri[haut][:, [0, 2, 1]]
        out.append((pos, tri))
    return out


def bouts_de_mur(ch, loin=1.3, large=0.10, creux=0.03):
    """Étroites bandes au ras du bord de l'enrobé, 1,3 m au-delà de chaque bout de mur (29/12) : le terrain, découpé autour du mur, y laissait
    entre lui et la route un jour de 2 à 5 cm par où l'on voyait le vide (Angèle g PK 1920, Peyruis d PK 3142)."""
    d = charge(); pk = ch["pk"]; A = np.asarray(ch["A"], float)[:, :2]; out = []
    for m in d["murs"] if d else []:
        s = _pk_final(ch, m); E = np.asarray(ch["G" if m["cote"] == "gauche" else "D"], float)
        for q in (np.arange(s[0] - loin, s[0] + 0.31, 0.2), np.arange(s[-1] - 0.3, s[-1] + loin + 0.01, 0.2)):
            e = np.column_stack([np.interp(q, pk, E[:, k]) for k in range(3)]); n = e[:, :2] - np.column_stack([np.interp(q, pk, A[:, k]) for k in (0, 1)]); n = np.column_stack([n / np.hypot(*n.T)[:, None], np.zeros(len(q))]); z = [0, 0, -creux]
            pos = np.vstack([e - 0.12 * n + z, e + large * n + z]); k = len(q); i = np.arange(k - 1); tri = np.concatenate([np.column_stack([i, k + i, k + i + 1]), np.column_stack([i, k + i + 1, i + 1])]); bas = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])[:, 2] < 0; tri[bas] = tri[bas][:, [0, 2, 1]]; out.append((pos, tri))
    return out


# --- maillages ----------------------------------------------------------------------------
def _bruit1d(s, graine, periode):
    r = np.random.default_rng(graine); k0 = np.floor(s.min() / periode) - 1; n = int((s.max() / periode) - k0) + 4
    v = r.uniform(-1, 1, n); u = s / periode - k0; i = np.floor(u).astype(int); f = u - i; f = f * f * (3 - 2 * f)
    return v[i] * (1 - f) + v[i + 1] * f


def _nappe(P, Q, u, v0, v1, vers):
    """Bande entre deux polylignes (N,3), normales vers `vers`, UV en mètres."""
    n = len(P); pos = np.vstack([P, Q]); i = np.arange(n - 1)
    tri = np.concatenate([np.column_stack([i, n + i, n + i + 1]), np.column_stack([i, n + i + 1, i + 1])])
    f = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]); neg = (f * vers[tri[:, 0] % n]).sum(1) < 0
    tri[neg] = tri[neg][:, [0, 2, 1]]
    uv = np.column_stack([np.concatenate([u, u]), np.concatenate([np.broadcast_to(v0, n), np.broadcast_to(v1, n)])]) / S_PAROI
    return pos, tri, uv


def _pieces(m11, ref, nappes):
    """[(pos L93, tri, uv)] -> pièce au format de 11 (glTF, normales par face)."""
    parts = []
    for pos, tri, uv in nappes:
        g = m11.m08.to_gltf(pos, ref).astype(np.float64)
        # L93 (x est, y nord, z haut) -> glTF (x est, y haut, z sud) : la rotation garde le sens des triangles
        parts.append({"pos": g, "nrm": m11.m08.normales(g, tri), "uv": uv, "idx": tri})
    out = m11.fusion(parts, "", ""); out["pos"] = out["pos"].astype(np.float32)
    return out


def photo():
    """Places des murs dans l'image déroulée des photos (ponts_photos.py), ou None."""
    f = REF / "ponts_photo.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() and (REF / "textures_projet" / "ponts_photo.webp").exists() else None


def _bande_photo(b, F, s, profil):
    """Nappes habillées par la photo déroulée, pour la bande `b`. `profil` : [(points (n,3) le long du mur, chemin a (m) depuis le bord
    extérieur du dessus)], du dehors vers la route puis vers le bas ; coupe aux bouts de la bande."""
    c = np.unique(np.concatenate([[b["s0"], b["s1"]], s[(s > b["s0"]) & (s < b["s1"])]])); X, Y = F["taille"]; t = F["texel_m"]; amax = (F["hauteur_px"] - 3) * t
    I = lambda V: np.column_stack([np.interp(c, s, V[:, j]) for j in range(3)])  # noqa: E731
    u = (b["x"] + 0.5 + (c - b["s0"]) / t * (np.ceil((b["s1"] - b["s0"]) / t) - 1) / max((b["s1"] - b["s0"]) / t, 1)) / X; out = []
    for (P, a), (Q, a2), vers in profil:
        w = lambda v: np.broadcast_to((b["y"] + 0.5 + np.minimum(v, amax) / t) / Y, len(c))  # noqa: E731
        pos, tri, _ = _nappe(I(P), I(Q), c, 0.0, 0.0, I(vers)); out.append((pos, tri, np.column_stack([np.concatenate([u, u]), np.concatenate([w(a), w(a2)])])))
    return out


def _mur(m, k, F=None):
    """Nappes d'un mur, par matière. `k` : graine ; `F` : image déroulée des photos (dessus et face côté route)."""
    p, n = m["p"], m["n"]; s = p["pk"]; e = p["demi"]; us = m["usure_m"]; N3 = np.column_stack([n, np.zeros(len(n))]); up = np.tile([0, 0, 1.0], (len(s), 1))
    C = np.column_stack([p["x"], p["y"]]); neuf = s <= m.get("neuf_jusqu_au_pk", -1e9)
    amp = np.where(neuf, 0.15 * us, us)
    bi, be = (_bruit1d(s, k * 10 + j, 0.9) * amp for j in (1, 2)); bz = (_bruit1d(s, k * 10 + 3, 0.7) * 0.6 + _bruit1d(s, k * 10 + 4, 2.7)) * amp
    zt = p["z_dessus"] + bz; ch = 0.035; cop = 0.09 if m["matiere"] == "pont_pierre" else 0.0
    zb = p["z_dessus"] - 1.1                                            # face intérieure : 60 cm sous la route
    def L(o, z):
        return np.column_stack([C + np.broadcast_to(o, len(s))[:, None] * n, z])
    ii, ee = -e + bi, e + be
    prof = {"dessus": [], "corps": [], "photo": []}
    bandes = [b for b in F["bandes"] if b["k"] == k - 1] if F else []
    if bandes:                                                         # vraie matière lue sur les photos : un seul profil, chaperon compris
        deb = 0.02 if cop else 0.0; E = m["epaisseur_m"]; bas_p = zt - (F["bas_m"] - 0.01); S = [(L(ee + deb, zt - ch - cop), 0.0), (L(ee + deb, zt - ch), 0.0), (L(ee - ch, zt), ch), (L(ii + ch, zt), E - ch), (L(ii - deb, zt - ch), E + ch)]
        S += [(L(ii - deb, zt - ch - cop), E + ch + cop), (L(ii, zt - ch - cop), E + ch + cop + 0.01)] if cop else []
        S += [(L(ii, bas_p), E + F["bas_m"] - 0.01)]; V = [N3, up + N3, up, up - N3, -N3] + ([-up, -N3] if cop else [])
        for b in bandes:
            prof["photo"] += _bande_photo(b, F, s, [(S[j], S[j + 1], V[j]) for j in range(len(S) - 1)])
        prof["corps"].append(_nappe(L(ii, zb), L(ii, bas_p), s, 0.0, bas_p - zb, -N3))
    else:
        prof["corps"].append(_nappe(L(ii, zb), L(ii, zt - ch - cop), s, 0.0, zt - ch - cop - zb, -N3))
    deb = 0.02 if cop else 0.0                                               # le chaperon dépasse de 2 cm
    if cop and not bandes:
        prof["dessus"].append(_nappe(L(ii, zt - ch - cop), L(ii - deb, zt - ch - cop), s, 0.0, deb, -up))
        prof["dessus"].append(_nappe(L(ii - deb, zt - ch - cop), L(ii - deb, zt - ch), s, 0.0, cop, -N3))
        prof["dessus"].append(_nappe(L(ee + deb, zt - ch - cop), L(ee + deb, zt - ch), s, 0.0, cop, N3))
    if not bandes:
        prof["dessus"].append(_nappe(L(ii - deb, zt - ch), L(ii + ch, zt), s, 0.0, ch * 1.4, up - N3))
        prof["dessus"].append(_nappe(L(ii + ch, zt), L(ee - ch, zt), s, 0.0, 2 * e, up))
        prof["dessus"].append(_nappe(L(ee - ch, zt), L(ee + deb, zt - ch), s, 0.0, ch * 1.4, up + N3))
    # face extérieure : du dessus au pied, avec l'ouverture de l'arche
    bas = p["z_pied_ext"] - 0.45; a = m["arche"]
    haut = zt - ch - cop
    if a:
        a0, a1 = a["pk"]; r = (a1 - a0) / 2; dans = (s > a0) & (s < a1)
        cintre = a["z_naissance"] + np.sqrt(np.clip(r * r - (s - (a0 + a1) / 2) ** 2, 0, None))
        blocs = [(s <= a0, bas), (dans, np.maximum(cintre, bas)), (s >= a1, bas)]
    else:
        blocs = [(np.ones(len(s), bool), bas)]
    for masque, b in blocs:
        i = np.flatnonzero(masque)
        if a and len(i):                                                      # joindre les blocs au bord de l'ouverture
            # (28/12 : le premier bloc aussi ; il s'arrêtait un point trop tôt et laissait une fente de 25 cm, du pied jusqu'en haut)
            i = np.unique(np.concatenate([i, [max(i[0] - 1, 0)] if masque is blocs[-1][0] else [], [min(i[-1] + 1, len(s) - 1)] if masque is blocs[0][0] else []]).astype(int))
        if len(i) < 2:
            continue
        P1, P2 = L(ee, b)[i], L(ee, haut)[i]
        prof["corps"].append(_nappe(P1, P2, s[i], (haut - b)[i], 0.0, N3[i]))
    # bouts
    for j, sens in ((0, -1.0), (-1, 1.0)):
        q = np.array([L(ii, np.minimum(zb, bas))[j], L(ee, np.minimum(zb, bas))[j], L(ee, zt - ch)[j], L(ee - ch, zt)[j], L(ii + ch, zt)[j], L(ii, zt - ch)[j]])
        w = np.zeros(3); w[:2] = (C[j] - C[1 if j == 0 else -2])
        tri = np.array([[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 5]])
        f = np.cross(q[1] - q[0], q[2] - q[0])
        if f @ w < 0:
            tri = tri[:, [0, 2, 1]]
        uv = np.column_stack([(q[:, :2] - q[0, :2]) @ n[j], q[:, 2] - q[0, 2]]) / S_PAROI
        prof["corps"].append((q, tri, uv))
    return prof


def _voute(g, d, a):
    """Voûte et piédroits entre les deux murs d'un pont."""
    s0, s1 = a["pk"]; r = (s1 - s0) / 2; th = np.linspace(0, np.pi, 17); s = (s0 + s1) / 2 - r * np.cos(th); z = a["z_naissance"] + r * np.sin(th)
    def ligne(m, s_, z_, o=-0.05):
        p = m["p"]; return np.column_stack([np.interp(s_, p["pk"], p["x_ext"]) + o * np.interp(s_, p["pk"], m["n"][:, 0]),
                                              np.interp(s_, p["pk"], p["y_ext"]) + o * np.interp(s_, p["pk"], m["n"][:, 1]), np.broadcast_to(z_, len(s_))])
    c = np.array([(s0 + s1) / 2]); cen = (ligne(g, c, a["z_naissance"]) + ligne(d, c, a["z_naissance"])) / 2
    G, D = ligne(g, s, z), ligne(d, s, z); out = [_nappe(G, D, r * th, 0.0, 6.0, cen - (G + D) / 2)]
    for sb in (s0, s1):
        zz = np.array([min(np.interp(sb, m["p"]["pk"], m["p"]["z_pied_ext"]) for m in (g, d)) - 0.6, a["z_naissance"]])
        q = np.full(2, sb); G, D = ligne(g, q, zz), ligne(d, q, zz)
        out.append(_nappe(G, D, zz - zz[0], 0.0, 6.0, cen - (G + D) / 2))
    return out


def _cylindre(P, Q, r, n=8):
    ax = Q - P; L = np.linalg.norm(ax); ax = ax / L; h = np.cross(ax, [0, 0, 1.0]); h /= np.linalg.norm(h); v = np.cross(h, ax)
    a = np.linspace(0, 2 * np.pi, n + 1); d = np.cos(a)[:, None] * h + np.sin(a)[:, None] * v
    return _nappe(P + r * d, Q + r * d, a * r, 0.0, L, d)


def _pave(x, y, dirx, cote, z0, z1):
    """Poteau carré, arêtes abattues de 1,5 cm."""
    u = np.array(dirx) / np.hypot(*dirx); w = np.array([-u[1], u[0]]); c = cote / 2; b = 0.015
    pts = np.array([[c - b, -c], [c, -c + b], [c, c - b], [c - b, c], [-c + b, c], [-c, c - b], [-c, -c + b], [-c + b, -c], [c - b, -c]])
    xy = np.array([x, y]) + pts[:, :1] * u + pts[:, 1:] * w; n = np.column_stack([xy - [x, y], np.zeros(len(xy))])
    per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    H = np.column_stack([xy, np.full(9, z1)]); out = [_nappe(np.column_stack([xy, np.full(9, z0)]), H, per, 0.0, z1 - z0, n)]
    T = np.vstack([[x, y, z1 + 0.01], H]); tri = np.array([[0, i, i + 1] for i in range(1, 9)])
    if np.cross(T[1] - T[0], T[2] - T[0])[2] < 0:
        tri = tri[:, [0, 2, 1]]
    return out + [(T, tri, (T[:, :2] - [x, y]) / S_PAROI)]


def ajouter(m11, ref, meshes, coll, ch=None):
    """Ajoute les trois ponts aux maillages de l'étape 11 (`meshes`) et à ses volumes de choc (`coll`)."""
    d = charge()
    if d is None:
        return []
    bilan = []; F = photo()
    for k, m in enumerate(d["murs"]):
        base = f"pont_{m['pont'].lower().replace('è', 'e')}_{m['cote']}"; q = _mur(m, k + 1, F); p = m["p"]
        meshes.append(m11.fusion([_pieces(m11, ref, q["corps"])], f"{base}_corps", m["matiere"]))
        neuf = m.get("neuf_jusqu_au_pk")
        if q["dessus"]:
            meshes.append(m11.fusion([_pieces(m11, ref, q["dessus"])], f"{base}_dessus", m["dessus"]))
        if q["photo"]:                                                         # dessus et face côté route : image des photos 360°
            meshes.append(m11.fusion([_pieces(m11, ref, q["photo"])], f"{base}_photo", "pont_photo"))
        if "barbacanes_pk" in m and not q["photo"]:                                               # trous d'eau au pied : rectangles sombres de 25 x 12 cm
            sg = []; zr = p["z_dessus"] - 0.44
            for b in m["barbacanes_pk"]:
                ss = np.array([b - 0.125, b + 0.125]); o = -m["epaisseur_m"] / 2 - 0.013
                xy = np.column_stack([np.interp(ss, p["pk"], p["x"]) + o * np.interp(ss, p["pk"], m["n"][:, 0]), np.interp(ss, p["pk"], p["y"]) + o * np.interp(ss, p["pk"], m["n"][:, 1])])
                z = np.interp(ss, p["pk"], zr); nn = np.column_stack([-np.column_stack([np.interp(ss, p["pk"], m["n"][:, j]) for j in (0, 1)]), np.zeros(2)])
                sg.append(_nappe(np.column_stack([xy, z]), np.column_stack([xy, z + 0.12]), ss, 0.0, 0.12, nn))
            meshes.append(m11.fusion([_pieces(m11, ref, sg)], f"{base}_barbacanes", "pont_trou"))
        # choc : un volume simple par mur, au mètre
        i = np.unique(np.append(np.arange(0, len(p["pk"]), 4), len(p["pk"]) - 1)); e = m["epaisseur_m"] / 2; C = np.column_stack([p["x"], p["y"]])[i]; n = m["n"][i]
        z1 = p["z_dessus"][i] if "poteaux" not in m else p["z_dessus"][i]; z0 = p["z_dessus"][i] - 1.1
        coll["beton" if m["matiere"] == "pont_beton" else "pierre"].append(m11.boite([np.column_stack([C + o * n, z]) for o, z in ((-e, z0), (e, z0), (e, z1), (-e, z1))], ref))
        bilan.append({"mur": base, "pk": [float(p["pk"][0]), float(p["pk"][-1])], "neuf_jusqu_a": neuf})
        if "poteaux" in m:
            c = d["poteaux_et_lisses"]; Q = m["poteaux"]; pv, li = [], []
            for j, o in enumerate(Q):
                a, b = Q[max(j - 1, 0)], Q[min(j + 1, len(Q) - 1)]; zsol = np.interp(o["pk"], p["pk"], p["z_dessus"])
                pv += _pave(o["x"], o["y"], (b["x"] - a["x"], b["y"] - a["y"]), c["cote_m"], zsol - 0.15, o["z_dessus"])
            for a, b in zip(Q[:-1], Q[1:]):
                for f in c["lisses_m"]:
                    za, zb = (np.interp(o["pk"], p["pk"], p["z_dessus"]) for o in (a, b))
                    li.append(_cylindre(np.array([a["x"], a["y"], za + f * (a["z_dessus"] - za)]), np.array([b["x"], b["y"], zb + f * (b["z_dessus"] - zb)]), c["diametre_m"] / 2))
            meshes.append(m11.fusion([_pieces(m11, ref, pv)], f"{base}_poteaux", "pont_beton")); meshes.append(m11.fusion([_pieces(m11, ref, li)], f"{base}_lisses", "pont_lisse"))
            L = np.array([[o["x"], o["y"]] for o in Q]); nn = np.array([m["n"][np.argmin(np.abs(p["pk"] - o["pk"]))] for o in Q]); zt = np.array([o["z_dessus"] for o in Q]); zz = np.array([np.interp(o["pk"], p["pk"], p["z_dessus"]) for o in Q])
            coll["beton"].append(m11.boite([np.column_stack([L + o * nn, z]) for o, z in ((-0.12, zz), (0.12, zz), (0.12, zt), (-0.12, zt))], ref))
    for a in d["arches"]:
        g, dr = (next(m for m in d["murs"] if m["pont"] == a["pont"] and m["cote"] == c) for c in ("gauche", "droite"))
        nom = a["pont"].lower().replace("è", "e")
        meshes.append(m11.fusion([_pieces(m11, ref, _voute(g, dr, a))], f"pont_{nom}_voute", g["matiere"]))
    if ch is not None:                                                         # assise 7 cm sous le bord : ferme le jour de 3 cm au bout des murs (28/12)
        meshes.append(m11.fusion([_pieces(m11, ref, [(q, tri, (q[:, :2] - q[0, :2]) / S_PAROI) for q, tri in sous_les_murs(ch, 0.12, -0.02, 0.07) + bouts_de_mur(ch)])], "pont_assise", "pont_pierre"))
    return bilan


def _tex(n, graine, teinte, taches, clair, joints=0.0):
    """Image de mur vieilli : teinte moyenne mesurée sur les photos, salissures sombres, coulures claires, joints de moellons."""
    import io
    from PIL import Image
    r = np.random.default_rng(graine); f = np.fft.fftfreq(n); k = np.hypot(*np.meshgrid(f, f)); k[0, 0] = 1
    def b(p):
        a = np.real(np.fft.ifft2(np.fft.fft2(r.standard_normal((n, n))) / k ** p)); return (a - a.mean()) / a.std()
    v = 1 + 0.10 * b(0.7) + 0.09 * b(1.6) - taches * np.clip(b(2.2) - 0.3, 0, None)
    img = np.asarray(teinte, float)[None, None] * v[..., None]
    w = np.clip(clair * (b(1.9) - 0.9), 0, 1)[..., None]; img = img * (1 - w) + np.array([0.60, 0.57, 0.51]) * w
    if joints:
        from scipy.spatial import cKDTree
        P = r.uniform(0, 1, (46, 2)) * [1, 1]; T = np.vstack([P + [i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)]); y, x = np.mgrid[0:n, 0:n] / n
        q = np.column_stack([x.ravel(), y.ravel()]) * [1, 1.0]; dd, ii = cKDTree(T * [1, 1.6]).query(q * [1, 1.6], k=2)
        j = np.clip(1 - (dd[:, 1] - dd[:, 0]).reshape(n, n) / 0.022, 0, 1)[..., None] * joints; pierre = r.uniform(0.8, 1.2, len(P))[ii[:, 0] % len(P)].reshape(n, n)
        img = img * pierre[..., None] * (1 - j) + np.array([0.46, 0.42, 0.36]) * j
    s = io.BytesIO(); Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(s, "JPEG", quality=88); return s.getvalue()


def matieres(px):
    """Matières propres à ces ponts (couleurs en sRVB lues sur les photos ; en jeu, voir data/reference/matieres_du_jeu.json)."""
    n = px // 2; P = {}
    if photo():
        import io
        from PIL import Image
        s = io.BytesIO(); Image.open(REF / "textures_projet" / "ponts_photo.webp").convert("RGB").save(s, "JPEG", quality=90); P = {"pont_photo": {"jpeg": s.getvalue(), "rough": 0.93}}
    return {**P, "pont_enduit": {"jpeg": _tex(n, 5, (0.45, 0.41, 0.36), 0.12, 0.25), "rough": 0.95}, "pont_dessus": {"jpeg": _tex(n, 6, (0.50, 0.44, 0.37), 0.16, 0.12), "rough": 0.97},
            "pont_pierre": {"jpeg": _tex(n, 7, (0.52, 0.49, 0.44), 0.14, 0.2, joints=0.8), "rough": 0.95}, "pont_dessus_clair": {"jpeg": _tex(n, 8, (0.66, 0.62, 0.55), 0.10, 0.2), "rough": 0.95},
            "pont_beton": {"jpeg": _tex(n, 9, (0.62, 0.60, 0.55), 0.08, 0.1), "rough": 0.9}, "pont_lisse": {"color": [0.55, 0.64, 0.56], "rough": 0.55},
            "pont_trou": {"color": [0.02, 0.018, 0.015], "rough": 1.0}}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "releve":
        releve()
    else:
        raise SystemExit(__doc__)
