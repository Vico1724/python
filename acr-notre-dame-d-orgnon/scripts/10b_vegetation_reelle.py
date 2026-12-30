"""Étape 10b : dans le couloir de la route, les vraies plantes remplacent le semis de l'étape 10 (27/12/2026).

    python scripts/10b_vegetation_reelle.py      (après 10 ; relançable : ses propres lignes sont d'abord retirées)

Entrées : data/reference/vegetation_reelle.csv.gz (plantes mesurées au laser, essences et troncs lus sur les photos 360°),
          data/reference/releve_bords/*.json (accotement, densité et espèces des buissons, tous les 10 à 15 m, septembre 2025),
          data/reference/essences_5m.png (essences au-delà), chaussee_precise.csv, mnt_lidarhd_50cm.tif, arbres.csv, arbustes.csv.gz.
Sorties : arbres.csv et arbustes.csv.gz réécrits. Colonnes ajoutées, lues par 16 et 09 : maillage, echelle, rehausse_m, lacet_deg,
          tangage_deg, tronc, tronc_echelle, tronc_base_m, tronc_diam_m, bord_m. Une ligne qui a un `maillage` est posée telle quelle.
Règles :
  - rien n'est rapetissé ni retiré pour dégager la route : le modèle est choisi, posé plus haut ou penché (plantes_du_bord.py) ;
  - le laser date de juin 2021, les photos de septembre 2025 : l'accotement (`larg`) est vidé de ses buissons, et la part du bord
    cachée par des buissons est ramenée, par fenêtres de 10 m, à celle lue sur les photos (retraits et ajouts) ;
  - un pied que ni le laser ni les photos ne montrent n'est jamais à moins de 1,2 m de l'enrobé.
"""
from __future__ import annotations

import collections
import csv
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buissons_photos  # noqa: E402
import sous_bois_photos  # noqa: E402
import colonnes_laser  # noqa: E402
import couvert_bas  # noqa: E402
import essences_du_paysage  # noqa: E402
import gabarit_vegetation  # noqa: E402
import pk_releve  # noqa: E402
import plantes_du_bord as pb  # noqa: E402
import prairies  # noqa: E402
import troncs_photos  # noqa: E402
import vergers  # noqa: E402
import vert_des_photos  # noqa: E402
import volumes_photos  # noqa: E402
from acr_geo import OUT, ROOT  # noqa: E402

REF = ROOT / "data" / "reference"
COULOIR_M = 58.0
VERT_MINI, VERT_ROCHE = 0.15, 0.22                  # part verte du volume sous laquelle une plante basse du laser n'existe pas (sur la roche : plus sûr)
LOIN_ENTIER_M = 24.0                                # au-delà : un modèle entier par arbre, à sa vraie hauteur
PLUS = ["maillage", "echelle", "rehausse_m", "lacet_deg", "tangage_deg", "tronc", "tronc_echelle", "tronc_base_m", "tronc_diam_m", "bord_m", "decale_x_m", "decale_y_m", "tronc_lacet_deg", "tronc_tangage_deg", "tronc_roulis_deg"]
MARQUE = "relevé laser et photos"
GROUPE = {"chene_vert": "persistant", "filaire": "persistant", "buis": "persistant", "genevrier": "genevrier", "chene_kermes": "persistant", "lentisque": "persistant", "arbousier": "persistant",
          "olivier": "persistant", "genet": "genet", "romarin": "garrigue", "thym": "garrigue", "ciste": "garrigue", "ronces": "ronces", "lierre": "ronces", "salsepareille": "ronces", "chene_blanc": "caduc",
          "frene": "caduc", "erable": "caduc", "pin_alep": "persistant"}


def sol(xy):
    import rasterio
    with rasterio.open(ROOT / "data" / "raw" / "mnt_lidarhd_50cm.tif") as s:
        z = np.array([v[0] for v in s.sample(xy)], float)
    return np.where(z < -1000, np.nan, z)


def bords_lus():
    """Relevé des photos par côté, au PK final : pk, accotement, part cachée par des buissons (0-1), leur hauteur, part d'herbe haute, espèces."""
    P, vus = [], set()
    for f in sorted((REF / "releve_bords").glob("bords_*.json")):
        P += json.loads(f.read_text(encoding="utf-8"))
    P = [e for e in sorted(P, key=lambda e: e["pk"]) if not (e["photo"] in vus or vus.add(e["photo"]))]; pk = pk_releve.convertir([e["pk"] for e in P]); o = np.argsort(pk); out = {}
    for c in "gd":
        L = []
        for k in o:
            e = P[k][c]; b = e.get("buis") or {}; esp = b.get("esp") or []; poids = {q: 1.0 / (i + 1) for i, q in enumerate(esp)}; tot = sum(poids.values()) or 1; r = collections.Counter()
            for q, v in poids.items():
                if q in GROUPE:
                    r[GROUPE[q]] += v
            herbe = poids.get("herbe_haute", 0) / tot; lar = float(e.get("larg") or 0)
            L.append((float(pk[k]), min(lar, 8.0), float(b.get("dens") or 0) / 100, float(b.get("h") or 1.0), herbe, dict(r) or {"garrigue": 1.0}, e.get("apres") or "", e.get("sol") or ""))
        out[c] = L
    return out


def lire_table():
    with gzip.open(REF / "vegetation_reelle.csv.gz", "rt", encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    num = lambda k: np.array([float(r[k] or "nan") for r in L])  # noqa: E731
    V = {"xy": np.column_stack([num("x_l93"), num("y_l93")]), "c": np.column_stack([num("x_houppier"), num("y_houppier")]), "H": num("hauteur_m"), "base": num("base_m"), "R": num("rayon_m"), "diam": num("diametre_m"),
            "etage": num("etage").astype(int), "ess": np.array([r["essence"] for r in L], dtype=object), "photo": np.array([r["source"] != "laser" for r in L])}
    corriger(V, L); V["forme"] = formes_lues(V); return V


MANQUANTES = []          # plantes relues sur photo que ni le laser ni l'inventaire n'avaient


def ajouter_manquantes(V):
    """Plantes de plantes_corrigees.json sans aucune plante de la table à moins de 2 m : lignes en plus (30/12/2026)."""
    if not MANQUANTES:
        return V, 0
    n = len(MANQUANTES); E = [e for _, e in MANQUANTES]; P = np.array([q for q, _ in MANQUANTES]); H = np.array([float(e["hauteur_m"]) for e in E]); W = {"xy": P, "c": P.copy(), "H": H, "base": 0.1 * H, "R": np.array([float(e["rayon_m"]) for e in E]), "diam": np.array([float(pb.diametre(e["essence"], h)) for e, h in zip(E, H)]), "etage": np.ones(n, int), "ess": np.array([e["essence"] for e in E], dtype=object), "photo": np.ones(n, bool), "forme": np.array([""] * n)}
    print(f"plantes relues sans équivalent dans la table, ajoutées : {n}", flush=True); return {k: np.concatenate([V[k], W[k].astype(V[k].dtype)]) for k in V}, n


def corriger(V, L):
    """Vergers et plantes relues à la main (data/reference/plantes_corrigees.json) : sur place, sans changer le nombre ni l'ordre des lignes."""
    f = REF / "plantes_corrigees.json"
    if not f.exists():
        return
    J = json.loads(f.read_text(encoding="utf-8")); n = 0
    for e in J["vergers"]:
        g = shapely.contains_xy(shapely.Polygon(e["contour"]), V["c"][:, 0], V["c"][:, 1]) & (V["H"] >= 1.5) & (V["H"] <= 4.6) & ~V["photo"]; V["ess"][g] = e["essence"]; n += int(g.sum())
    B = pb.bords()
    for e in J["plantes"]:
        q = np.array([[np.interp(e["pk_m"], B[0], B[1][e["cote"]][:, k]) for k in (0, 1)]]); u = pb.vers_l_exterieur(np.array([e["pk_m"]]), np.array([-1.0 if e["cote"] == "gauche" else 1.0])); q = (q + e["bord_m"] * np.asarray(u).reshape(1, 2))[0]
        d = np.hypot(*(V["c"] - q).T); i = int(d.argmin())
        if d[i] > 2.0:
            MANQUANTES.append((q, e)); continue                                  # ajoutée plus loin (ajouter_manquantes) : la table garde ici son ordre
        V["ess"][i], V["H"][i], V["R"][i], V["base"][i], V["etage"][i] = e["essence"], e["hauteur_m"], e["rayon_m"], 0.1 * e["hauteur_m"], 1; V["c"][i] = V["xy"][i] = q; V["photo"][i] = True; n += 1                        # vue sur les photos : ni une aire ni un objet ne l'ôte
    for e in J.get("essences", []):                                             # arbres du laser dont l'essence se lit sur les photos
        q = np.array([[np.interp(e["pk_m"], B[0], B[1][e["cote"]][:, k]) for k in (0, 1)]]); u = pb.vers_l_exterieur(np.array([e["pk_m"]]), np.array([-1.0 if e["cote"] == "gauche" else 1.0])); q = (q + e["bord_m"] * np.asarray(u).reshape(1, 2))[0]
        g = (np.hypot(*(V["c"] - q).T) < e["rayon_m"]) & (V["H"] >= e["hauteur_min_m"]); V["ess"][g] = e["essence"]; n += int(g.sum())
    print(f"plantes corrigées à la main : {n}")


FORMES = (("B4", ("quatre troncs",)), ("B3", ("trois troncs", "plusieurs troncs", "plusieurs gros troncs", "cépée", "bouquet")), ("B2", ("deux troncs", "double tronc", "tronc double", "troncs en v ", "jumeau", "jumel")),
          ("S", (" en s ", "tortueux", "tordu", "coudé")))


def formes_lues(V):
    """Forme du tronc de chaque arbre : « B2 » à « B4 » = plusieurs gros troncs partant du pied, « S » = tronc tors, « » = droit. Lue dans la
    description des arbres relevés sur les photos ; tirée au sort pour les autres, dans des proportions un peu plus faibles (on relève
    d'abord les arbres remarquables)."""
    from scipy.spatial import cKDTree
    n = len(V["H"]); out = np.full(n, "", dtype=object); chene = np.array([e.startswith("chene") for e in V["ess"]]); pin = np.array(["pin" in e for e in V["ess"]]); a = np.random.default_rng(77).random(n)
    out[chene & (a < 0.22)] = "S"; out[chene & (a > 0.90)] = "B2"; out[chene & (a > 0.96)] = "B3"; out[pin & (a < 0.12)] = "S"; out[pin & (a > 0.97)] = "B2"
    with open(REF / "releve_objets.csv", encoding="utf-8") as f:
        R = [r for r in csv.DictReader(f) if r["type"] == "arbre"]
    d, k = cKDTree(V["xy"]).query(np.array([[float(r["x_l93"]), float(r["y_l93"])] for r in R]), distance_upper_bound=1.0)
    for r, i, dd in zip(R, k, d):
        if np.isfinite(dd) and V["photo"][i]:
            t = " " + r["desc"].lower().replace(",", " ").replace(";", " ") + " "; out[i] = next((f for f, mots in FORMES if any(q in t for q in mots)), "")
    return out


def sous_les_pins(V):
    """Petit arbre donné pour un pin par l'infrarouge alors qu'il tient tout entier sous la première branche d'un grand pin : un pin n'y pousse pas, c'est le sous-bois
    de chênes verts des photos (30/12/2026 : murs d'aiguilles pâles au ras de la route, PK 2902 d). Seulement les plantes que les photos n'ont pas nommées."""
    from scipy.spatial import cKDTree
    pin = np.array([e.startswith("pin") for e in V["ess"]]); g = np.flatnonzero(pin & (V["H"] > 9.0) & (V["base"] > 2.0)); p = np.flatnonzero(pin & (V["H"] < 9.0) & ~V["photo"]); n = 0
    if not len(g) or not len(p):
        return 0
    zg, zp = sol(V["xy"][g]) + V["base"][g], sol(V["xy"][p]) + V["H"][p]; K = cKDTree(V["c"][g])
    for i, z in zip(p, zp):
        if any(math.hypot(*(V["c"][g[j]] - V["c"][i])) < V["R"][g[j]] + 0.3 * V["R"][i] and z < zg[j] + 0.8 for j in K.query_ball_point(V["c"][i], 8.0)):
            V["ess"][i] = "chene_vert"; n += 1
    return n


def otees(V):
    """Plantes que les photos ne montrent pas (clé « otees » de plantes_corrigees.json) : vrai pour celles à ôter."""
    f = REF / "plantes_corrigees.json"; out = np.zeros(len(V["H"]), bool); B = pb.bords()
    for e in json.loads(f.read_text(encoding="utf-8")).get("otees", []) if f.exists() else []:
        q = np.array([[np.interp(e["pk_m"], B[0], B[1][e["cote"]][:, k]) for k in (0, 1)]]); u = pb.vers_l_exterieur(np.array([e["pk_m"]]), np.array([-1.0 if e["cote"] == "gauche" else 1.0])); q = (q + e["bord_m"] * np.asarray(u).reshape(1, 2))[0]
        g = (np.minimum(np.hypot(*(V["c"] - q).T), np.hypot(*(V["xy"] - q).T)) < e["rayon_m"]) & (V["H"] <= e["hauteur_max_m"]); out |= g; print(f"plante ôtée, PK {e['pk_m']} {e['cote']} : {int(g.sum())}")
    return out


def hors_des_otees(L):
    """Feuillage ajouté d'après le laser : rien là où une plante a été ôtée à la main (clé « otees » de plantes_corrigees.json, 29/12/2026)."""
    f = REF / "plantes_corrigees.json"; E = json.loads(f.read_text(encoding="utf-8")).get("otees", []) if f.exists() else []; B = pb.bords()
    if not L or not E:
        return L
    P = np.array([[float(r["x_l93"]) + float(r.get("decale_x_m") or 0), float(r["y_l93"]) + float(r.get("decale_y_m") or 0)] for r in L]); H = np.array([float(r["hauteur_m"]) for r in L]); oter = np.zeros(len(L), bool)
    for e in E:
        q = np.array([[np.interp(e["pk_m"], B[0], B[1][e["cote"]][:, k]) for k in (0, 1)]]); u = pb.vers_l_exterieur(np.array([e["pk_m"]]), np.array([-1.0 if e["cote"] == "gauche" else 1.0])); q = (q + e["bord_m"] * np.asarray(u).reshape(1, 2))[0]; oter |= (np.hypot(*(P - q).T) < e["rayon_m"]) & (H <= e["hauteur_max_m"])
    return [r for r, o in zip(L, oter) if not o]


def garder(V, k):
    return {a: v[k] for a, v in V.items()}


def accorder_aux_photos(V, B, lus, rng):
    """Buissons : retire ceux de l'accotement, puis ramène la part du bord cachée à celle lue sur les photos."""
    import vert_des_photos
    vert = vert_des_photos.lire(); pk, t, b, _ = pb.au_bord(V["xy"], B); buis = np.array([e.startswith("buisson") for e in V["ess"]]) | (V["H"] < 2.5); oter = np.zeros(len(pk), bool); ajouts = []; n_acc = n_dens = 0
    for c, sg in (("g", -1), ("d", 1)):
        L = lus[c]; s = np.array([e[0] for e in L]); lar, dens, hb, herbe = (np.array([e[k] for e in L]) for k in (1, 2, 3, 4)); cote = (t < 0) == (sg < 0); ici = cote & (pk > -160) & (pk < 6270)
        acc = ici & buis & ~V["photo"] & (b < np.interp(pk, s, lar) - 0.35); oter |= acc; n_acc += int(acc.sum())
        # bande vue de la route : du bout de l'accotement à 4 m plus loin
        larg = np.interp(pk, s, lar); bande = ici & ~oter & (b < larg + 4.0) & (V["base"] < 1.3) & (V["H"] > 0.5)
        for p0 in np.arange(-155.0, 6265.0, 10.0):
            i = int(np.argmin(np.abs(s - (p0 + 5)))); d = float(np.interp(p0 + 5, s, dens)) * (1 - 0.7 * float(np.interp(p0 + 5, s, herbe))); q = np.arange(p0, p0 + 10, 0.25); k = np.flatnonzero(bande & (pk > p0 - 4) & (pk < p0 + 14)); vu = np.zeros(len(q), bool)
            for j in k:
                vu |= np.abs(q - pk[j]) < V["R"][j]
            if vu.mean() > 1.25 * d + 0.12:                              # débroussaillé depuis 2021
                for j in sorted((j for j in k if buis[j] and not V["photo"][j] and p0 <= pk[j] < p0 + 10), key=lambda j: b[j]):
                    if vu.mean() <= 1.1 * d + 0.05:
                        break
                    oter[j] = True; n_dens += 1; vu = np.zeros(len(q), bool)
                    for m in k:
                        if not oter[m]:
                            vu |= np.abs(q - pk[m]) < V["R"][m]
            e = L[i]; noms, poids = list(e[5]), np.array(list(e[5].values())); poids = poids / poids.sum(); h0 = float(np.interp(p0 + 5, s, hb)); la = float(np.interp(p0 + 5, s, lar)); essais = 0
            while vu.mean() < d - 0.03 and essais < 80 and e[6] not in ("parapet", "aire", "chemin", "mur"):
                essais += 1; libre = np.flatnonzero(~vu); p = q[rng.choice(libre)] + rng.uniform(-0.2, 0.2); g = noms[rng.choice(len(noms), p=poids)]; h = float(np.clip(h0 * rng.uniform(0.5, 1.15) * (0.6 if g == "garrigue" else 1.0), 0.35, 2.6)); r = h * rng.uniform(0.45, 0.65); bo = la + 0.55 * r + 1.6 * rng.uniform() ** 1.5
                if vert is not None and vert_des_photos.part_verte(vert, p, c, bo, 0.75 * r) < VERT_MINI + 0.1:                                        # rien de vert à cet endroit sur la photo
                    continue
                ajouts.append((p, sg, bo, h, r, f"buisson_{g}")); vu |= np.abs(q - p) < r
    V = garder(V, ~oter); P, L_ = B; m = len(ajouts)
    if m:
        p, sg, bo, h, r = (np.array([a[k] for a in ajouts]) for k in range(5)); E = np.where((sg < 0)[:, None], *(np.column_stack([np.interp(p, P, L_[k][:, j]) for j in (0, 1)]) for k in ("gauche", "droite"))); xy = E + pb.vers_l_exterieur(p, sg) * bo[:, None]
        neuf = {"xy": xy, "c": xy, "H": h, "base": np.zeros(m), "R": r, "diam": np.full(m, np.nan), "etage": np.full(m, 3), "ess": np.array([a[5] for a in ajouts], dtype=object), "photo": np.zeros(m, bool), "forme": np.full(m, "", dtype=object)}
        V = {k: np.concatenate([V[k], neuf[k]]) for k in V}
    return V, {"buissons_otes_de_l_accotement": n_acc, "buissons_otes_debroussailles": n_dens, "buissons_ajoutes_d_apres_photos": m}


def sans_feuillage_sur_photo(V):
    """Plantes basses du laser (2021) que les photos de septembre 2025 ne montrent pas : coupées depuis, ou bosse de rocher, tronc, parapet pris
    pour une plante. Vrai si leur volume, vu des trois photos les plus proches, n'a presque rien de vert (vert_des_photos.py). Seuils réglés sur
    vingt découpes de photos : sous 0,06 aucune vraie plante, autour de 0,20 une sur deux ; plus haut sur la roche, où le fond n'est jamais vert."""
    import roche_lidar
    import vert_des_photos
    from scipy.spatial import cKDTree
    vert = vert_des_photos.lire_plantes(len(V["H"])); R, _ = roche_lidar.charger(); T = cKDTree(np.vstack([R[c][0][R[c][1]][:, :2] for c in "gd"])); roche = T.query(V["c"], distance_upper_bound=0.35)[0] < 0.35
    return (vert < np.where(roche, VERT_ROCHE, VERT_MINI)) & ~V["photo"]


def remarquables(V):
    """Arbres de arbres_remarquables.json : (V sans les plantes qu'ils remplacent, lignes à écrire dans arbres.csv)."""
    f = REF / "arbres_remarquables.json"; L = json.loads(f.read_text(encoding="utf-8"))["arbres"] if f.exists() else []; lignes = []; oter = np.zeros(len(V["H"]), bool)
    for e in L:
        xy = np.array([[e["x_l93"], e["y_l93"]]]); oter |= (np.hypot(*(V["c"] - xy).T) < e["vide_m"]) | (np.hypot(*(V["xy"] - xy).T) < min(e["vide_m"], 1.2)); pk, t, b, zr = (v[0] for v in pb.au_bord(xy, pb.bords())); z = float(sol(xy)[0]); a = math.radians(e.get("vers_azimut_deg", 0.0)); ang = e.get("penche_deg", 0.0)
        lac = math.degrees(math.atan2(-math.cos(a), math.sin(a))) if ang else (e["pk_m"] * 137.5) % 360 - 180; F = pb.formes(); nom, ech, base = e["tronc"] or ("", 1.0, 0.0)            # sans tronc du projet : le modèle du jeu montre le sien
        q = {"x_l93": f"{xy[0, 0]:.2f}", "y_l93": f"{xy[0, 1]:.2f}", "z_sol_m": f"{z if np.isfinite(z) else zr:.2f}", "dist_axe_m": f"{abs(t):.1f}", "pk_m": f"{pk:.1f}", "cote": "gauche" if t < 0 else "droite", "tangage_deg": f"{-ang:.1f}", "bord_m": f"{b:.2f}", "essence": pb.MODELES[e["essence"]][0], "regle_essence": MARQUE, "detection": "arbre remarquable"}
        for k, (m, s, pied) in enumerate(e["feuillage"] or [("aucun", 1.0, 0.0)]):
            m_ = m.rsplit("/", 1)[-1]; vrai = m != "aucun"; lignes.append(q | {"hauteur_m": f"{pied + F[m_][1] * s if vrai else e['hauteur_m']:.2f}", "famille_jeu": (pb.ARBRES + m).rsplit("/", 1)[0] if vrai else "", "element_jeu_propose": m_ if vrai else "", "maillage": f"/Game/{pb.ARBRES}{m}" if vrai else "aucun", "echelle": f"{s:.3f}", "rehausse_m": f"{pied:.2f}",
                           "lacet_deg": f"{(lac + 137.0 * k + 180) % 360 - 180:.1f}", "diametre_houppier_m": f"{2 * F[m_][2].max() * s if vrai else e['diametre_houppier_m']:.1f}", "tronc_diam_m": "0.00" if k else f"{e['tronc_diam_m']:.2f}"} | ({} if k or not nom else {"tronc": nom, "tronc_echelle": f"{ech:.3f}", "tronc_base_m": f"{base:.2f}"}))
    return garder(V, ~oter), lignes, int(oter.sum())


def morceaux(V, buis):
    """Morceaux de houppier que le laser a comptés comme des arbres (quatre sur dix) : un feuillage qui commence haut, sous ou contre
    la cime d'un voisin plus grand. Ils gardent leur feuillage, mais n'ont pas de tronc : sinon la route était bordée de colonnes."""
    from scipy.spatial import cKDTree
    H, base, R, c = V["H"], V["base"], V["R"], V["c"]; ia = np.flatnonzero(~buis); T = cKDTree(c[ia]); f = np.zeros(len(H), bool)
    for i in ia:
        if V["photo"][i] or not (base[i] >= 0.62 * H[i] or (V["etage"][i] >= 2 and base[i] > 3.0)):
            continue
        j = ia[T.query_ball_point(c[i], R[i] + 6.0)]; j = j[j != i]
        f[i] = ((H[j] > H[i] + 0.3) | ((H[j] > H[i] - 1.0) & (R[j] > 1.3 * R[i])))[(np.hypot(*(c[j] - c[i]).T) < R[i] + R[j] + 0.8) & (H[j] > base[i])].any()
    return f


def aires_degagees(V, buis):
    """Aires de gravier et entrées de chemins : rien n'y pousse. Vrai là où une plante non photographiée a son pied."""
    import constructions
    import regles_arbres
    import shapely
    U = shapely.union_all([p.buffer(0.3) for p, _ in regles_arbres.emprises_degagees(ROOT)] + [p.buffer(0.15) for p in constructions.contours_cunettes()]); shapely.prepare(U); return shapely.contains_xy(U, V["xy"][:, 0], V["xy"][:, 1]) & ~V["photo"]


def degager_les_objets(V, buis):
    """Aucun tronc à travers un véhicule ou une tente, aucun buisson sur un panneau ou un objet de la course. Les arbres sont poussés
    juste à côté (la place d'un véhicule lu en vidéo est juste à un mètre près), les buissons ôtés ou, s'ils sont en photo, écartés."""
    import mobilier
    from scipy.spatial import cKDTree
    rayon = []; pts = []
    for o in mobilier.objets()[0]:
        t = o["type"]
        if t.startswith(("rocher", "gris_", "projet_Poteau", "projet_Grillage", "projet_Borne", "projet_JambeDeForce", "projet_PiquetBois")):
            continue
        b = (o.get("bornes_cm") or mobilier.charger()["types"].get(t, {}).get("bornes_cm") or {"min": [-30, -30, 0], "max": [30, 30, 100]}); lo, hi = np.array(b["min"][:2]) / 100, np.array(b["max"][:2]) / 100
        a = math.atan2(-o["dir"][1], o["dir"][0]) + math.radians(o.get("lacet_relatif_deg", 0.0) + o.get("lacet_en_plus_deg", 0.0)); ux, uy = np.array([math.cos(a), -math.sin(a)]), np.array([-math.sin(a), -math.cos(a)])      # axes X et Y du modèle, en L93
        large = max(hi - lo) > 2.0; g = np.array([(x, y) for x in np.arange(lo[0], hi[0] + 0.01, 0.4) for y in np.arange(lo[1], hi[1] + 0.01, 0.4)]) if large else np.zeros((1, 2))                                # véhicule : un point tous les 40 cm
        pts.append(np.array([o["x"], o["y"]]) + g[:, :1] * ux + g[:, 1:] * uy); rayon += [0.45 if large else 0.0] * len(g)
    P, rayon = np.vstack(pts), np.array(rayon); T = cKDTree(P); d, k = T.query(V["xy"], distance_upper_bound=6.0); ici = np.isfinite(d); k = np.where(ici, k, 0); besoin = np.where(buis, np.maximum(rayon[k], 0.25) + 0.75 * V["R"], rayon[k] + 0.15)
    pris = ici & (d < besoin) & (buis | (rayon[k] > 0)); oter = pris & buis & ~V["photo"]; n = 0
    for i in np.flatnonzero(pris & ~oter):
        for _ in range(40):                                               # un pas de 20 cm à la fois, à l'opposé du point le plus proche, jamais vers la route
            dd, kk = T.query(V["xy"][i])
            if dd >= (max(rayon[kk], 0.25) + 0.75 * V["R"][i] if buis[i] else rayon[kk] + 0.15):
                break
            pk, t = pk_releve.reperer(V["xy"][i:i + 1]); ext = pb.vers_l_exterieur(pk, t)[0]; v = V["xy"][i] - P[kk]; v = v / max(np.hypot(*v), 1e-6); v = v - ext * min(float(v @ ext), 0.0) + 0.5 * ext; pas = 0.2 * v / np.hypot(*v); V["xy"][i] += pas; V["c"][i] += pas
        n += 1
    return ~oter, {"plantes_ecartees_des_objets": n, "buissons_otes_devant_les_objets": int(oter.sum())}


def main():
    rng = np.random.default_rng(1002); B = pb.bords(); V = lire_table(); lus = bords_lus(); faux = sans_feuillage_sur_photo(V)
    vides, base_ = volumes_photos.absentes(V, vert_des_photos.lire_plantes(len(V["H"]))); releves = int((base_ > V["base"]).sum()); V["base"] = base_; disparus = faux | vides | otees(V)          # NDO (29/12/2026) : volumes du premier plan vus par les photos
    disparus = (V["c"][disparus], V["R"][disparus], V["H"][disparus]), disparus; V = garder(V, ~disparus[1]); V, n_verger = vergers.poser(V); V, n_relues = ajouter_manquantes(V); V, n_col = colonnes_laser.poser(V); V, troncs_vus = troncs_photos.poser(V, B); n_sous = sous_les_pins(V); V, a_part, remplacees = remarquables(V); V, vus_ = volumes_photos.completer(V, lus, np.random.default_rng(2926)); V, bilan = accorder_aux_photos(V, B, lus, rng); bilan["volumes_des_photos"] = {"plantes_basses_que_les_photos_traversent": int((vides & ~faux).sum()), "branches_basses_relevees": releves, "buissons_ajoutes": vus_}; bilan["troncs_des_photos"] = troncs_vus; bilan["colonnes_du_laser"] = n_col; bilan["arbres_de_verger"] = n_verger; bilan["plantes_relues_ajoutees"] = n_relues; bilan["petits_pins_devenus_chenes_verts"] = n_sous; V, compte = couvert_bas.completer(V, lus, rng); bilan["couvert_bas"] = compte; V, compte = buissons_photos.completer(V, lus, rng, pb, B); bilan["buissons_des_photos"] = compte; V, bilan["sous_bois_des_photos"] = sous_bois_photos.poser(V, lus, rng); vides, _ = volumes_photos.absentes(V, np.full(len(V["H"]), np.nan)); V = garder(V, ~vides); bilan["volumes_des_photos"]["ajouts_traverses_par_les_photos"] = int(vides.sum()); import couvert_lu; V, bilan["garrigue_lue"] = couvert_lu.completer(V, lus, np.random.default_rng(2925));          # NDO (29/12/2026) : garrigue basse à la densité lue sur les photos
    # NDO (30/12/2026) : hauteur des plantes basses relue sur les photos (profondeur recalée sur le sol nu) : un tapis de 10 à 40 cm n'est plus un buisson de 1 à 2 m
    import hauteurs_basses
    V, bilan["hauteurs_relues"] = hauteurs_basses.accorder(V, lus, np.random.default_rng(3012))
    bilan["arbres_remarquables"] = {"lignes": len(a_part), "plantes_remplacees": remplacees}; buis = np.array([e.startswith("buisson") for e in V["ess"]])
    bilan["plantes_absentes_des_photos"] = int(faux.sum())
    aire = aires_degagees(V, buis); oter = aire & (buis | ((V["base"] < 2.5) & (V["H"] < 7.0))); V["base"] = np.where(aire & ~buis, np.maximum(V["base"], 3.0), V["base"]); tondu = vergers.tondu(V["c"], V["H"], buis, B) | (prairies.buissons(V["c"], V["H"], buis) & ~V["photo"]); bilan["buissons_otes_des_pres_tondus"] = int((tondu & ~oter).sum()); oter |= tondu; V = garder(V, ~oter); aire = aire[~oter];          # NDO : un grand arbre au-dessus d'une aire garde ses branches
    buis = buis[~oter]; n = len(V["H"]); bilan["plantes_otees_des_aires"] = int(oter.sum())
    libre, compte = degager_les_objets(V, buis); V = garder(V, libre); aire = aire[libre]; buis = buis[libre]; n = len(V["H"]); bilan |= compte
    bout = morceaux(V, buis) | (aire & ~buis) | (V["forme"] == "-")    # feuillage seul, sans tronc (« - » : les photos n'en montrent pas là)
    # pied : jamais sur la route ; un pied non vu reste à 1,2 m au moins
    pk, t, b, zr = pb.au_bord(V["xy"], B); vu = V["photo"] | (np.hypot(*(V["xy"] - V["c"]).T) > 0.01); mini = np.where(buis, 0.55 * V["R"], np.where(V["photo"], 0.25, np.where(vu, 0.5, 1.2 + 1.1 * rng.random(n)))); court = np.maximum(mini - b, 0)
    V["xy"] = V["xy"] + pb.vers_l_exterieur(pk, t) * court[:, None]; deplaces = int(((court > 0) & ~buis).sum()); loin_ = court > 4.5; pk, t, b, zr = pb.au_bord(V["xy"], B); _, _, bc, _ = pb.au_bord(V["c"], B); ext = pb.vers_l_exterieur(pk, t)
    # NDO (29/12/2026) : un arbre du haut d'une paroi n'a pas son pied dans la face de la roche (pieds_sur_roche.py)
    import pieds_sur_roche
    pied0 = V["xy"].copy(); V["xy"], sans_, bilan["pieds_sur_la_roche"] = pieds_sur_roche.vers_la_crete(V["xy"], ext, ~buis & ~bout, V["photo"] & (troncs_photos.accord(pied0) > 1.4), sol); bout = bout | sans_; pk, t, b, zr = pb.au_bord(V["xy"], B)
    z = sol(V["xy"]); z = np.where(np.isfinite(z), z, zr); dz = z - zr
    # NDO (29/12/2026) : le laser compte la hauteur depuis le sol sous la cime ; un pied posé plus haut ou plus bas sur le talus ne monte ni ne descend l'arbre
    zc = sol(V["c"]); mont_ = np.where(buis | ~np.isfinite(zc), 0.0, np.clip(zc - z, -0.3 * V["H"], 0.3 * V["H"])); V["H"] = V["H"] + mont_; V["base"] = np.where(buis, V["base"], np.maximum(V["base"] + mont_, 0.0)); bilan["cimes_remises_a_leur_altitude"] = {"arbres": int((np.abs(mont_) > 0.5).sum()), "ecart_median_m": round(float(np.median(np.abs(mont_[np.abs(mont_) > 0.5]))), 2) if (np.abs(mont_) > 0.5).any() else 0.0}
    # les troncs que les photos montrent restent visibles : feuillages relevés, buissons rabattus (jamais de plus de 70 %)
    mini, maxi, vues = troncs_photos.degager(V["c"], V["R"], V["H"], z, buis, sol); bas_ = np.where(buis, np.maximum(maxi, 0.3 * V["H"]), np.inf); bilan["troncs_a_voir"] = {"lignes_de_vue": vues, "feuillages_releves": int((mini > V["base"]).sum()), "buissons_rabattus": int((bas_ < V["H"]).sum())}; V["H"] = np.minimum(V["H"], bas_)
    # penché : du pied vers la vraie cime
    d = V["c"] - V["xy"]; dist = np.hypot(*d.T); ang = np.where(~buis & (dist > 0.25), np.minimum(np.degrees(np.arctan2(dist, 0.62 * V["H"])), pb.PENCHE_MAX), 0.0); u = d / np.maximum(dist, 1e-6)[:, None]
    # le houppier va à sa vraie place : ce que le penchant ne rattrape pas (12° au plus) devient un décalage du feuillage, un demi-rayon au plus
    alea = rng.random(n); reste = d - u * (np.tan(np.radians(ang)) * 0.62 * V["H"])[:, None]; long_ = np.hypot(*reste.T); h_j = np.maximum(np.maximum(V["base"], mini) + 0.15 * (V["H"] - V["base"]), 0.6); touffe = np.array([str(f)[:1] == "B" for f in V["forme"]]) | ((V["H"] < 9.5) & (V["base"] < 3.2) & (alea < 0.5) & ~np.array(["pin" in e for e in V["ess"]])); rattrape = np.where(touffe, np.maximum((0.21 - np.tan(np.radians(ang))) * h_j + 0.3, 0.3), np.maximum((pb.DEPORT_MAX - np.tan(np.radians(ang))) * h_j + 0.2, 0.2))          # NDO (29/12/2026) : un tronc se courbe, il ne se couche pas
    dec = np.where((buis | (long_ < 0.05))[:, None], 0.0, reste * np.minimum(1.0, np.minimum(0.5 * V["R"] + 0.2, rattrape) / np.maximum(long_, 1e-6))[:, None]); long_ = np.hypot(*dec.T)
    import inclinaison_troncs
    pente = inclinaison_troncs.lire(pied0); bilan["troncs_a_pente_mesuree"] = int(np.isfinite(pente[:, 0]).sum()); pente *= np.minimum(1.0, 0.44 / np.maximum(np.hypot(*pente.T), 1e-6))[:, None]; mesure = np.isfinite(pente[:, 0]) & ~buis & ~bout; pente = np.where(np.isfinite(pente), pente, np.clip(np.random.default_rng(1003).normal(0, 0.05, (n, 2)), -0.12, 0.12))
    # NDO (29/12/2026) : penchant mesuré sur les photos : le tronc le suit (à un léger cintre près) et le houppier se met à son bout, tourné vers la cime du laser. Avant, le tronc
    # visait la cime : un pin droit du PK 2425 se couchait de vingt degrés vers le houppier de son voisin.
    # Le penchant est mesuré jusqu'à 5 m de haut : jusque-là le tronc le suit à 45 cm près ; plus haut, il peut se courber davantage vers sa cime.
    ecart_permis = lambda h: 0.15 + 0.06 * np.minimum(h, 5.0) + 0.15 * np.maximum(h - 5.0, 0.0); bout_ = pente * h_j[:, None]; ecart_ = u * (np.tan(np.radians(ang)) * h_j)[:, None] + dec - bout_; bout_ += ecart_ * np.minimum(1.0, ecart_permis(h_j) / np.maximum(np.hypot(*ecart_.T), 1e-6))[:, None]; mont = np.maximum(0.62 * V["H"] - h_j, 1.0); axe_ = (d - bout_) / mont[:, None]; axe_ *= np.minimum(1.0, math.tan(math.radians(pb.PENCHE_MAX)) / np.maximum(np.hypot(*axe_.T), 1e-6))[:, None]; na = np.hypot(*axe_.T)
    ang = np.where(mesure, np.degrees(np.arctan(na)), ang); u = np.where((mesure & (na > 1e-3))[:, None], axe_ / np.maximum(na, 1e-6)[:, None], u); dec = np.where(mesure[:, None], bout_ - axe_ * h_j[:, None], dec); long_ = np.where(mesure, np.hypot(*dec.T), long_); loin_cime = np.hypot(*(d - bout_ - axe_ * mont[:, None]).T); bilan["cimes_a_plus_d_un_metre_du_laser"] = int((mesure & (loin_cime > 1.0)).sum())
    vers = -(u * ext).sum(1) * np.sin(np.radians(ang)); sur = np.maximum(V["R"] - bc, 0)
    # tronc au bord de son houppier : ce que ni le penchant ni le décalage ne rattrapent rétrécit le modèle posé sur le tronc, et le côté du houppier qui manque
    # alors vient du laser (feuillage_manquant.py) ; sinon tout le houppier était posé à 2 ou 4 m de sa vraie place
    resid = np.where(mesure, loin_cime, np.maximum(np.hypot(*reste.T) - np.minimum(long_, 0.25 * np.maximum(V["base"] - 0.5, 0.0)), 0.0)); R_pose = np.where(~buis & (b < LOIN_ENTIER_M) & (resid > 0.6) & (resid > 0.3 * V["R"]), np.maximum(V["R"] - 0.8 * resid, np.maximum(0.45 * V["R"], 0.6)), V["R"]); bilan["houppiers_retrecis_sur_leur_tronc"] = int((R_pose < V["R"]).sum())
    # buissons : un modèle choisi d'après la hauteur et la largeur ; arbres : feuillage étagé (jusqu'à quatre modèles près de la route, un seul au loin)
    B_ = {k: np.zeros(n, dtype=(object if k == "maillage" else float)) for k in ("maillage", "echelle", "rayon", "haut_modele")}; feuillage = [None] * n; nom = np.empty(n, dtype=object)

    def etage(i):
        ess = V["ess"][i] if V["ess"][i] in pb.MODELES else "chene_blanc"; gros = 0.5 * (float(V["diam"][i]) if np.isfinite(V["diam"][i]) else float(pb.diametre(ess, V["H"][i])))
        return pb.etager(ess, float(V["H"][i]), float(V["base"][i]), float(R_pose[i]), float(b[i]), float(dz[i]), float(sur[i]), float(vers[i]), 4 if b[i] < 12 else 2, np.random.default_rng([2912, int(20 * V["xy"][i, 0]), int(20 * V["xy"][i, 1])]),          # un tirage par arbre : corriger une plante ne redessine pas toutes les autres
                         vrai=gabarit_vegetation.avancee(pk[i], t[i]) if b[i] < 9 else None, decale=(float(long_[i]), float(-(dec[i] @ ext[i]))), r_tronc=gros, penche=float(ang[i]), mini=float(mini[i]), sans_tronc=bool(bout[i]), mesure=bool(mesure[i]))
    for e in sorted(set(V["ess"])):
        k = np.flatnonzero(V["ess"] == e)
        if e.startswith("buisson"):
            nom[k] = pb.BUISSONS[e][0]
            for m in np.array_split(k, max(1, len(k) // 6000)):
                r = pb.habiller(e, V["H"][m], V["base"][m], V["R"][m], b[m], dz[m], sur[m], np.zeros((len(m), 10)), rng, False)
                for a in B_:
                    B_[a][m] = r[a]
            continue
        ess = e if e in pb.MODELES else "chene_blanc"; nom[k] = pb.MODELES[ess][0]
        for i in k:
            if b[i] >= LOIN_ENTIER_M:
                feuillage[i] = pb.entier(ess, float(V["H"][i]), float(V["base"][i]), float(V["R"][i]), rng); continue
            feuillage[i] = etage(i)
    # troncs des photos encore cachés par les modèles posés, plus larges que les vraies plantes : ceux-là sont repris, deux fois au plus
    lignes = troncs_photos.lignes_de_vue(sol); F = pb.formes(); repris = []
    for _ in range(2):
        I, X, h_, r_ = [], [], [], []
        for i in np.flatnonzero((b < 13) & ~loin_):
            for e, (m, s, pied, *w) in enumerate([(B_["maillage"][i], B_["echelle"][i], 0.0)] if buis[i] else feuillage[i]):
                q = F[m.rsplit("/", 1)[1]]; ec = dec[i] * w[1] + ext[i] * w[0] * (e > 0 or pied < 0.1) if w else (0.0, 0.0); I.append(i); X.append((V["xy"][i, 0] + ec[0], V["xy"][i, 1] + ec[1], z[i] + pied)); h_.append(q[1] * s); r_.append(q[2] * s)
        I, X = np.array(I), np.array(X); lo, hi = troncs_photos.encore_caches(X, np.array(h_), np.array(r_), lignes); lo += X[:, 2] - z[I]; hi += X[:, 2] - z[I]; j = np.isfinite(hi); besoin = np.zeros(n); plafond = np.full(n, np.inf); np.maximum.at(besoin, I[j], lo[j]); np.minimum.at(plafond, I[j], hi[j])
        k = np.unique(I[j]); repris.append(len(k)); mini[k] = np.maximum(mini[k], besoin[k]); bs = k[buis[k]]; V["H"][bs] = np.clip(plafond[bs], 0.35 * V["H"][bs], 0.8 * V["H"][bs])
        for i in k[~buis[k]]:
            feuillage[i] = etage(i)
        for i in bs:
            r = pb.habiller(V["ess"][i], V["H"][[i]], V["base"][[i]], V["R"][[i]], b[[i]], dz[[i]], sur[[i]], np.zeros((1, 10)), rng, False)
            for a in B_:
                B_[a][i] = r[a][0]
    bilan["troncs_a_voir"]["plantes_reprises"] = repris
    garde = ~loin_ & ~(bout & (b >= LOIN_ENTIER_M)); bilan["morceaux_de_houppier_sans_tronc"] = int((bout & garde).sum()); bilan["morceaux_lointains_otes"] = int((bout & ~garde).sum())
    lacet = rng.uniform(-180, 180, n); lacet = np.where(ang > 0, np.degrees(np.arctan2(-u[:, 1], u[:, 0])), lacet); tang = np.where(ang > 0, -ang, np.where(buis, 0.0, rng.uniform(-2.5, 2.5, n)))
    axe = B[1]["axe"][:, :2]; F = pb.formes()
    # étages et cimes que le laser n'a pas vus : rétrécis ou ôtés
    import ciel_photos
    import feuillage_manquant
    scene = feuillage_manquant.Scene(); M = []
    for i in np.flatnonzero(garde & ~buis & (b < 14)):
        for e, (chemin, s, pied, recul, part) in enumerate(feuillage[i]):
            a = math.radians(-tang[i]); lac = math.radians(lacet[i]); q = V["xy"][i] + dec[i] * part + ext[i] * recul * (e > 0 or pied < 0.1) + np.array([math.cos(lac), -math.sin(lac)]) * pied * math.sin(a); M.append(((i, e), e > 0, float(q[0]), float(q[1]), float(z[i]) + pied * math.cos(a), chemin.rsplit("/", 1)[1], s, float(lacet[i]), float(tang[i]), pied))
    facteur, taille = feuillage_manquant.elaguer(scene, F, M)
    import densite_feuillage                                              # NDO (29/12/2026) : là où le laser et les photos traversent le sous-bois, on voit les troncs, pas des boules de feuilles
    clair = densite_feuillage.lire(scene)
    if clair is not None:
        bilan["sous_bois_clairs"] = densite_feuillage.eclaircir(scene, F, M, facteur, clair)
    for i in {k[0] for k in facteur}:
        L_ = []
        for e, (chemin, s, pied, *w) in enumerate(feuillage[i]):
            f = facteur.get((i, e), 1.0)
            if f > 0:
                L_.append((chemin, s * f, pied + (0.0 if f == 1.0 else (0.5 if e else 1.0) * (1 - f) * F[chemin.rsplit("/", 1)[1]][1] * s), *w))
        feuillage[i] = L_
    from scipy.spatial import cKDTree
    da = cKDTree(axe).query(V["xy"])[0]; pousse = {}; absents = set(); vides = ciel_photos.vide(scene)
    # deux passes : la première donne la vraie place de chaque houppier ; on le compare alors au ciel que les photos voient (ciel_photos.py), puis tout est refait avec sa taille corrigée
    for passe in (0, 1):
        arbres, arbustes = [], []; troncs = collections.Counter(); reduits = []; inclines = []; sauts = []; cles = []          # sauts : le houppier vient au bout du tronc mesuré, jamais l'inverse
        verts_ = pb.encore_verts(pk, t, b)
        for i in np.flatnonzero(garde):
            if i in absents:
                continue
            def ligne(chemin, s, pied, x, y, haut, lac):
                chemin = pb.saison(chemin, V["xy"][i], verts_[i])
                return {"x_l93": f"{x:.2f}", "y_l93": f"{y:.2f}", "z_sol_m": f"{z[i]:.2f}", "hauteur_m": f"{haut:.2f}", "dist_axe_m": f"{da[i]:.1f}", "pk_m": f"{pk[i]:.1f}", "cote": "gauche" if t[i] < 0 else "droite",
                        "famille_jeu": chemin[len("/Game/"):].rsplit("/", 1)[0], "element_jeu_propose": chemin.rsplit("/", 1)[1], "maillage": chemin, "echelle": f"{s:.3f}", "rehausse_m": f"{pied:.2f}",
                        "lacet_deg": f"{lac:.1f}", "tangage_deg": f"{tang[i]:.1f}", "bord_m": f"{b[i]:.2f}"}
            if buis[i]:
                arbustes.append(ligne(B_["maillage"][i], B_["echelle"][i], 0.0, *V["xy"][i], B_["haut_modele"][i], lacet[i]) | {"diametre_m": f"{2 * B_['rayon'][i]:.2f}"}); continue
            T = None if bout[i] else pb.tronc(feuillage[i], V["H"][i], V["ess"][i], V["diam"][i], alea[i], ang[i], V["forme"][i]); diam = 0.0 if bout[i] else V["diam"][i] if np.isfinite(V["diam"][i]) else float(pb.diametre(V["ess"][i], V["H"][i]))
            saut = np.zeros(2); tige = None
            for e, (chemin, s, pied, recul, part) in enumerate(feuillage[i]):
                m = chemin.rsplit("/", 1)[1]; x, y = V["xy"][i]; ecart = dec[i] * part + ext[i] * recul * (e > 0 or pied < 0.1) - saut
                if mesure[i]:                                             # tronc au penchant mesuré : chaque étage est centré sur lui, à sa hauteur
                    z_ = pb.vise(m, s, pied, len(feuillage[i])) if not e else pied + 0.3 * F[m][1] * s; tau = u[i] * math.sin(math.radians(ang[i])); g_ = dec[i] + tau * z_ - pente[i] * z_
                    ecart = (pb.trace_du_tronc(tige, [z_])[0] if e and tige else pente[i] * z_ + g_ * min(1.0, float(ecart_permis(z_)) / max(math.hypot(*g_), 1e-6))) - tau * z_ + ext[i] * recul * (e > 0 or pied < 0.1)
                libre_ = pousse.get((i, e), np.zeros(2)); ecart = ecart + libre_            # houppier poussé hors du ciel des photos : le haut du tronc se courbe vers lui, le pied garde son penchant
                lac = lacet[i] if ang[i] > 0 else (lacet[i] + 137.0 * e + 180) % 360 - 180
                q = ligne(chemin, s, pied, x, y, pied + F[m][1] * s, lac) | {"diametre_houppier_m": f"{2 * F[m][2].max() * s:.1f}", "essence": nom[i], "regle_essence": MARQUE, "detection": "étage de feuillage" if e else "photo" if V["photo"][i] else "laser", "tronc_diam_m": "0.00" if e else f"{diam:.2f}", "decale_x_m": f"{ecart[0]:.2f}", "decale_y_m": f"{ecart[1]:.2f}"}
                if T and not e:
                    haut_ = pb.vise(m, s, pied, len(feuillage[i])); w = np.array([math.cos(math.radians(lac)), -math.sin(math.radians(lac))]) * math.sin(math.radians(-tang[i])) * haut_ + ecart; m_, s_, base_, la_, ta_, ro_ = pb.courber(T, w, haut_, pente[i], bool(mesure[i]))          # NDO (29/12/2026) : le bas du tronc suit la pente vue sur les photos
                    q |= {"tronc": m_, "tronc_echelle": f"{s_:.3f}", "tronc_base_m": f"{base_:.2f}", "tronc_lacet_deg": f"{la_:.1f}", "tronc_tangage_deg": f"{ta_:.1f}", "tronc_roulis_deg": f"{ro_:.1f}"}; saut = w - pb.trace_du_tronc(q, [haut_])[0]; ecart = ecart - saut; q |= {"decale_x_m": f"{ecart[0]:.2f}", "decale_y_m": f"{ecart[1]:.2f}"}; sauts.append(math.hypot(*saut)); tige = q; troncs[m_] += 1; inclines.append(math.hypot(ta_, ro_))
                arbres.append(q); cles.append((i, e))
            if abs(max(p + F[c.rsplit("/", 1)[1]][1] * s for c, s, p, *_ in feuillage[i]) - V["H"][i]) > 0.5:
                reduits.append(i)
        if passe == 0:
            pas_vus, bilan["silhouettes_sur_le_ciel"] = ciel_photos.accorder_les_arbres(scene, F, vides, arbres, cles, feuillage, pousse, {i for i in np.flatnonzero(garde) if V["photo"][i]}); absents |= pas_vus
    bilan["houppiers_ramenes_au_bout_de_leur_tronc"] = {"plus_de_15_cm": int(sum(s > 0.15 for s in sauts)), "plus_de_1_m": int(sum(s > 1.0 for s in sauts))}
    scene.L = (scene.L & ~vides) | ciel_photos.vide(scene, "A")            # le laser est de 2021 : là où les photos de 2025 voient le ciel, son feuillage n'existe plus ; ailleurs les arbres ont poussé
    if clair is not None:
        scene.L &= clair >= densite_feuillage.VIDE * 0.4                  # rien à ajouter dans un feuillage trop clair pour nos modèles pleins
    # rien devant la roche que les photos montrent nue : buissons et étages ôtés, arbres rapetissés autour de leur cime ou de leur pied
    regards = feuillage_manquant.regards_vers_la_roche(); trop = feuillage_manquant.devant_la_roche(F, arbres, regards); trop_b = feuillage_manquant.devant_la_roche(F, arbustes, regards); arbustes = [q for i, q in enumerate(arbustes) if i not in trop_b]
    for i in trop:
        q = arbres[i]; s = float(q["echelle"]); haut = F[q["element_jeu_propose"]][1] * s; q["echelle"] = f"{0.7 * s:.3f}"; q["rehausse_m"] = f"{float(q['rehausse_m']) + (0.3 * haut if float(q['rehausse_m']) > 0.5 else 0.0):.2f}"; q["hauteur_m"] = f"{float(q['rehausse_m']) + 0.7 * haut:.2f}"; q["diametre_houppier_m"] = f"{0.7 * float(q['diametre_houppier_m']):.1f}"
    arbres = [q for i, q in enumerate(arbres) if not (i in trop and q["detection"] == "étage de feuillage")]; bilan["devant_la_roche_nue"] = {"buissons_otes": len(trop_b), "arbres_et_etages": len(trop)}
    plus, bilan["feuillage_du_laser"] = feuillage_manquant.completer(scene, F, arbres, arbustes, disparus[0], lignes, B, axe, sol, MARQUE, vides); plus = hors_des_otees(plus); trop = feuillage_manquant.devant_la_roche(F, plus, regards); arbres += [q for i, q in enumerate(plus) if i not in trop]; bilan["feuillage_du_laser"] |= taille | {"otes_devant_la_roche": len(trop)}
    arbres, bilan["silhouettes_sur_le_ciel_ajouts"] = ciel_photos.accorder_les_etages(scene, F, vides, arbres)
    arbres, bilan["feuillage_sans_support"] = feuillage_manquant.raccrocher(F, arbres, B, sol)
    import branches
    import troncs_suspendus
    bilan["branches_de_pin"] = branches.brancher(F, arbres)                     # NDO : les petits pins posés loin de leur fût deviennent des branches
    bilan["bas_de_tronc_suspendus"] = troncs_suspendus.corriger(F, arbres)      # NDO : pas de tronc du jeu coupé net en l'air
    # au-delà du couloir : le semis de l'étape 10, avec l'essence de la carte
    fa, fb = OUT / "arbres.csv", OUT / "arbustes.csv.gz"; r = list(csv.DictReader(open(fa, encoding="utf-8"))); champs = [c for c in r[0] if c not in PLUS]; r = [q for q in r if q.get("regle_essence") != MARQUE]
    xy = np.array([[float(q["x_l93"]), float(q["y_l93"])] for q in r]); loin = pb.au_bord(xy, B)[2] >= COULOIR_M; P = essences_du_paysage.parts(xy[:, 0], xy[:, 1]); hors = []
    CHOIX = [("pin d'Alep", "Foliage/Trees/AleppoPine", "SM_AleppoPine04"), ("chêne vert", "Foliage/Trees/Boxthorn", "SM_Boxthorn02"), ("chêne pubescent", "Foliage/Trees/BlackmapleMonteCarlo", "SM_BlackmapleMonteCarlo02")]
    for i in np.flatnonzero(loin):
        q = r[i]
        if P is not None and q["essence"] in ("pin d'Alep", "chêne vert", "chêne pubescent"):
            k = int((rng.random() > np.cumsum(P[i])).sum().clip(0, 2)); q["essence"], q["famille_jeu"], q["element_jeu_propose"] = CHOIX[k]; q["regle_essence"] = "carte des essences (photos aériennes)"
        hors.append(q)
    ta, tb = fa.with_name(fa.name + ".neuf"), fb.with_name(fb.name + ".neuf")          # NDO : ces tables servent aussi d'entrée ; une écriture interrompue ne doit pas les perdre
    with open(ta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, champs + PLUS, lineterminator="\n", restval=""); w.writeheader(); w.writerows(a_part + arbres + hors)
    with gzip.open(fb, "rt", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    champs = [c for c in r[0] if c not in PLUS]; r = [q for q in r if not q.get("maillage")]; xy = np.array([[float(q["x_l93"]), float(q["y_l93"])] for q in r]); loin = pb.au_bord(xy, B)[2] >= COULOIR_M; hors_b = [q for q, k in zip(r, loin) if k]
    with gzip.GzipFile(tb, "wb", mtime=0) as brut:
        import io
        f = io.TextIOWrapper(brut, encoding="utf-8", newline=""); w = csv.DictWriter(f, champs + PLUS, lineterminator="\n", restval=""); w.writeheader(); w.writerows(arbustes + hors_b); f.flush()
    ta.replace(fa); tb.replace(fb)
    pres = garde & ~buis & (b < 10); ne = np.array([len(f) if f else 0 for f in feuillage]); bas = np.array([min(e[2] for e in f) if f else 0.0 for f in feuillage])
    bilan |= {"arbres_reels": int((garde & ~buis).sum()), "modeles_de_feuillage": len(arbres), "buissons_reels": len(arbustes), "arbres_au_dela": len(hors), "arbustes_au_dela": len(hors_b), "pieds_ecartes_de_la_route": deplaces,
              "retires_trop_loin_de_leur_place": int((~garde).sum()), "dont_photographies": int((~garde & V["photo"]).sum()), "hauteur_changee_de_plus_de_50_cm": len(reduits), "dont_a_moins_de_10_m": int(sum(b[i] < 10 for i in reduits)),
              "a_moins_de_10_m": {"arbres": int(pres.sum()), "etages_moyens": round(float(ne[pres].mean()), 2), "feuillage_au_sol": int((bas[pres] < 0.3).sum()), "bas_du_feuillage_median_m": round(float(np.median(bas[pres])), 2), "houppiers_decales_de_plus_de_50_cm": int((long_[pres] > 0.5).sum()), "troncs_inclines_de_plus_de_12_deg": int(sum(a > 12.5 for a in inclines)), "penches": int((ang[pres] > 3).sum())},
              "echelles_5_50_95": [round(float(v), 2) for v in np.percentile([float(q["echelle"]) for q in arbres], [5, 50, 95])], "troncs": dict(sorted(troncs.items())),
              "modeles": dict(collections.Counter(q["element_jeu_propose"] for q in arbres).most_common())}
    (OUT / "vegetation_reelle_bilan.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); print(json.dumps(bilan, ensure_ascii=False))


if __name__ == "__main__":
    main()
