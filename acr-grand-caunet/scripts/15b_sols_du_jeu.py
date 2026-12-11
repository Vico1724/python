"""Sols « façon jeu », première moitié : dit, pour chaque demi-mètre du terrain, de quelles matières le sol est fait.

Pourquoi. Jusqu'ici notre terrain portait la photo aérienne de l'IGN : juste vue de loin, floue de près (20 cm par
point au mieux). Le jeu habille ses terrains autrement : six matières détaillées qui se répètent (paillis forestier,
aiguilles de pin, herbe haute, herbe sèche, terre, cailloux), mélangées d'après des « masques » peints, et teintées par
une carte de couleur vue du ciel. Ce script prépare le mélange ; scripts/16_paquet_unreal.py en tire les masques et la
carte dans le repère du jeu (--sol jeu), et le terrain prend pour parent le matériau de terrain de Bollène.

Sources, toutes déjà dans data/raw (IGN) : hauteur de la végétation (MNS - MNT du LiDAR HD, 50 cm), photo infrarouge
(vigueur de la végétation, NDVI), photo couleur (clarté du sol nu), emprise de la chaussée (chaussee_precise.csv).

Règles (proportions, dont la somme fait 1 avec le paillis, qui est la matière de fond du jeu) :
  sous les arbres (plus de 2 à 5 m de haut)   aiguilles de pin et paillis, mêlés par un bruit doux ;
  garrigue (0,4 à 2 m)                         herbe sèche, cailloux, un peu d'aiguilles et de paillis ;
  sol ouvert et vert                           herbe sèche, herbe haute là où la végétation est très vigoureuse ;
  sol ouvert et nu                             cailloux s'il est clair (calcaire), terre s'il est sombre ;
  à moins de 1,5 m de la chaussée              cailloux (accotement) ; sous la chaussée : cailloux.
Ce sont des règles de bon sens, pas un relevé de terrain : elles donnent la bonne matière au bon endroit dans les
grandes lignes (forêt, garrigue, clairière, accotement), pas au mètre près.

Sorties (modele/sols_jeu/) : proportions_l93.npz (cinq couches, 0 à 255, 50 cm), couleur_1m.npy (photo moyennée à 1 m
pour la carte de couleur), sols_jeu.json (emprise, parts de chaque matière), apercu_matieres.jpg.
Usage : python scripts/15b_sols_du_jeu.py
"""
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.features import rasterize
from scipy import ndimage as ndi
from shapely.geometry import Polygon
from shapely.ops import unary_union

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
RAW, OUT = RACINE / "data" / "raw", RACINE / "modele" / "sols_jeu"
COUCHES = ["aiguilles_de_pin", "herbe_haute", "herbe_seche", "terre", "cailloux"]      # matières 2 à 6 du jeu
COULEURS_APERCU = {"paillis": (176, 160, 132), "aiguilles_de_pin": (150, 105, 60), "herbe_haute": (70, 140, 50),
                   "herbe_seche": (190, 175, 95), "terre": (120, 90, 70), "cailloux": (205, 200, 190)}
ACCOTEMENT_M = 1.5                # (ancien réglage : largeur de l'accotement de cailloux, gardé pour le bilan)
# Relevé du quatrième essai (13/11/2026) : sur une vingtaine de paires, l'accotement d'herbe verte rase de la route
# réelle (1 à 3 m, souvent jusqu'au ras de l'enrobé) était rendu en gravier gris ou en terre. Le liseré de pierraille
# est donc réduit à un filet, et l'herbe verte prend presque toute la bande.
ACCOTEMENT_LISERE_DE_M = 0.02     # le liseré de pierraille est plein jusqu'à 2 cm du bord de l'enrobé...
ACCOTEMENT_LISERE_M = 0.40        # ... et s'efface à 40 cm
ACCOTEMENT_HERBE_M = (2.2, 3.6)   # la bande d'herbe verte est pleine jusqu'à 2,2 m du bord et s'efface à 3,6 m
PENTE_ROCHE = (30.0, 48.0)       # degrés : en dessous, pas de roche ; au-dessus, roche à 85 %
NDVI_NU, NDVI_VERT = 0.03, 0.15
NDVI_VIGOUREUX = (0.30, 0.42)
CLARTE_CALCAIRE = (90.0, 130.0)
# Portage de Mazaugues - Rougiers (11/12/2026, bas-côtés « en photo à plat ») : sol ouvert « nu » sur la photo d'été
# (voir main) : parts d'herbe sèche, de dalle calcaire (là où la photo est claire) et de terre (là où elle est sombre) ;
# le fond pierreux uni ne garde que le reste (10 à 25 %). Aires « pierre » (aires_et_pistes.json) : dalle et herbe sèche,
# le reste en fond pierreux.
SOL_OUVERT_NU = {"herbe_seche": 0.55, "dalle_si_clair": 0.35, "terre_si_sombre": 0.25}
AIRE_PIERRE = {"dalle": 0.45, "herbe_seche": 0.10}
# Bande d'accotement (11/12/2026) : verte là où la photo infrarouge voit de la végétation, comme jusqu'ici ; là où elle
# n'en voit pas (accotement nu), herbe sèche, cailloux et terre au lieu d'un vert imposé.
ACCOTEMENT_NU = {"herbe_seche": 0.40, "cailloux": 0.22, "terre": 0.18}
# Carte de couleur (T_Sol_Carte de 16_paquet_unreal.py, photo à 1 m) : jusqu'à CARTE_BORD_M[0] du bord de la chaussée, la
# couleur des abords (anneau de CARTE_ANNEAU_M), adoucie, au lieu de la photo, qui y montre l'enrobé gris, les voitures
# et l'ombre portée des arbres ; fondu jusqu'à CARTE_BORD_M[1]. Ce sont alors les matières du jeu qui dessinent le bord.
CARTE_BORD_M = (2.5, 6.0)
CARTE_ANNEAU_M = (2.5, 9.0)
# Sols variés des abords (11/12/2026, essai du jour, captures k3, k5 et k6 : talus et bas-côtés en terre grise uniforme
# semée de blocs ; Street View, captures k7 à k9 : garrigue, herbe sèche, litière de feuilles et d'aiguilles, terre,
# cailloux, mousse, la roche affleurant par bancs). Diagnostic (docs/14_apres_essai_du_13_11.md § 23) : les talus
# « éboulis » relevés sur la reconnaissance (parois_rocheuses.json, 1,2 km de bord à gauche entre les PK 516 et 2 467)
# recevaient un mélange fixe à 80 % (45 % de terre, 20 % de cailloux, le reste en fond pierreux), le même partout, quoi
# que disent le LiDAR et l'infrarouge (PK 2 378 : 11 m de couvert de pins au-dessus du talus) ; et partout, les matières
# étaient des fondus doux (30 % de ceci, 30 % de cela) que le jeu rend comme une seule matière moyenne.
# Talus « éboulis » : la roche (cailloux) là où le masque de roche nue la voit et par bancs, de la terre par plaques, de
# l'herbe sèche et de la litière d'après la végétation relevée, un peu de mousse au nord. (part remplacée, puis parts)
TALUS_ROCAILLE = {"remplace": 0.60, "cailloux": (0.14, 0.34), "terre": (0.08, 0.20), "herbe_seche": (0.18, 0.22),
                  "litiere": (0.08, 0.34), "mousse": 0.07}
# Taches : chaque matière est renforcée ou affaiblie par un bruit qui lui est propre (exp(gamma x bruit centré)), à trois
# échelles (en points de 50 cm : 1,5 m, 4 m, 10 m), puis les parts sont renormalisées : mêmes parts en moyenne, mais des
# plaques de litière, d'herbe, de terre et de cailloux qui se relaient au lieu d'un mélange uniforme. Hors de la chaussée
# et du liseré ; pleines jusqu'à portee_m de la chaussée, effacées jusqu'à 2 x portee_m.
TACHES = {"gamma": 1.7, "mailles_px": (3, 8, 20), "poids": (0.40, 0.38, 0.22), "portee_m": 40.0, "moyenne_px": 16}
# Mousse (herbe rase verte du jeu, matière 3, faute de mousse parmi les six) : versants tournés au nord, plus sous le
# couvert ; jamais sur la roche nue ni en pente raide.
MOUSSE = {"part": 0.13, "pente_deg": (6.0, 20.0), "couvert": 0.6}
# Relevé Street View des bords (data/reference/releve_bords_sv.json, s'il existe) : sur les 5 premiers mètres (fondu
# jusqu'à 8 m), les parts calculées sont tirées vers les parts relevées, avec le poids x la confiance du relevé.
SV_BORDS = {"fichier": "data/reference/releve_bords_sv.json", "bande_m": (5.0, 8.0), "poids": 0.6,
            "correspondance": {"herbe_verte": "herbe_haute", "mousse": "herbe_haute", "herbe_seche": "herbe_seche",
                               "garrigue": "herbe_seche", "litiere": "aiguilles_de_pin", "aiguilles": "aiguilles_de_pin",
                               "feuilles": "aiguilles_de_pin", "terre": "terre", "cailloux": "cailloux", "roche": "cailloux",
                               "dalle": "cailloux", "gravier": "paillis"}}
# Carte de couleur près de la route : une part de la couleur des matières (palette tirée des vues Street View : litière
# rousse, herbe paille, terre ocre, calcaire crème, mousse olive), à la clarté locale de la carte, plus un bruit de
# clarté et de chaleur à 8 et 30 m : la teinte varie au lieu d'un aplat. Pleine jusqu'à portee_m[0], effacée à [1].
CARTE_TEINTES = {"part": 0.38, "portee_m": (14.0, 30.0), "bruit": (0.10, 0.05),
                 "palette": {"paillis": (168, 156, 134), "aiguilles_de_pin": (124, 94, 64), "herbe_haute": (96, 104, 62),
                             "herbe_seche": (176, 158, 108), "terre": (150, 116, 84), "cailloux": (198, 190, 172)}}
GRAINE = 20261112
# Aires de gravier de la zone de départ (parking du Grand Caunet, PK -72 à -22 à gauche ; aire du départ, PK -3 à +12 à
# droite). Test de la douzième version (14/11/2026, directeur) : « le parking à gauche me semble vraiment bac à sable ».
# Ces emprises « pierre » ne portaient que le fond pierreux clair (matière 1), uni sur 1 000 m², à bord net, sans un
# arbre (l'emprise les retire), sans une touffe ni une pierre (16 n'en sème pas sur les aires). Street View (captures 7,
# 9, 12, 16) montre un gravier calcaire blanc grossier, des ornières de terre brune aux accès, de l'herbe et de la terre
# sur les bords et des chênes verts dont la litière déborde sur le gravier. Dans cette fenêtre seulement (le reste de la
# spéciale ne change pas), le fond reçoit donc : de la roche calcaire en plaques (grain de gros gravier), deux ornières
# de terre le long des voies de circulation, de la litière et de la terre sous le couvert des arbres voisins, et une
# frange irrégulière d'herbe sèche et de terre sur le bord de l'emprise.
ZD_FENETRE_L93 = (916950.0, 6240930.0, 917070.0, 6241070.0)       # x0, y0, x1, y1
ZD_VOIES_L93 = [                                                   # axes des voies de circulation (orthophoto, Street View)
    [(917031.0, 6240972.5), (917013.0, 6240974.0), (916995.0, 6240975.0), (916993.5, 6240990.0), (917004.0, 6240997.5)],
    [(917011.5, 6240999.5), (917004.0, 6240990.0), (917001.0, 6240978.0)],
]
ZD_ORNIERE = {"ecart_m": 0.80, "sigma_m": 0.35}                    # ornières à ±0,8 m de l'axe de la voie
ZD_FRANGE_M = (0.4, 2.2)                                           # frange d'herbe et de terre sur le bord de l'emprise


def melange_aires_depart(p, emprises, forme, tr, sur_route, arbres_zd, fen):
    """Mélange du sol des aires « pierre » de la zone de départ (voir ZD_FENETRE_L93) ; p est modifié sur place. Rend un
    petit bilan."""
    import shapely
    from scipy.spatial import cKDTree
    l0, l1, c0, c1 = fen
    sous = (slice(l0, l1), slice(c0, c1))
    boite = shapely.box(*ZD_FENETRE_L93)
    polys = [g_ for g_, m_ in emprises if m_ == "pierre" and g_.intersects(boite)]
    if not polys:
        return {}
    from rasterio.transform import Affine
    trf = tr * Affine.translation(c0, l0)
    h, w = l1 - l0, c1 - c0
    nette = rasterize([(g_, 1) for g_ in polys], out_shape=(h, w), transform=trf, fill=0, all_touched=False, dtype="uint8").astype(bool)
    nette &= ~sur_route[sous]
    if not nette.any():
        return {}
    rng = np.random.default_rng(GRAINE + 7)
    g1, g2, g3 = bruit((h, w), 6, rng), bruit((h, w), 14, rng), bruit((h, w), 3, rng)    # 3 m, 7 m, 1,5 m
    dedans = ndi.distance_transform_edt(nette) * tr.a                                      # m jusqu'au bord de l'emprise
    # frange : largeur variable (bruit), pour que le bord ne soit plus une droite
    frange = (1.0 - marche(dedans, ZD_FRANGE_M[0], ZD_FRANGE_M[1] * (0.6 + 0.8 * g2))) * nette
    # ornières : distance de chaque point aux axes des voies, deux bandes à ±écart
    ys, xs = np.nonzero(nette)
    X, Y = trf * (xs + 0.5, ys + 0.5)
    pts = []
    for v in ZD_VOIES_L93:
        v = np.asarray(v, float)
        for a, b in zip(v[:-1], v[1:]):
            k = max(int(np.ceil(np.linalg.norm(b - a) / 0.1)), 1)
            pts.append(a + (b - a) * (np.arange(k) / k)[:, None])
    d_voie = cKDTree(np.vstack(pts)).query(np.column_stack([X, Y]))[0]
    orn = np.zeros((h, w), np.float32)
    o_ = ZD_ORNIERE
    orn[ys, xs] = np.exp(-0.5 * ((d_voie - o_["ecart_m"]) / o_["sigma_m"]) ** 2) * (0.75 + 0.25 * g3[ys, xs])
    couvert = np.clip(arbres_zd, 0.0, 1.0) * nette
    m = ndi.gaussian_filter(nette.astype(np.float32), 0.8)                                # raccord doux avec l'extérieur
    q = {}
    q["cailloux"] = (0.20 + 0.25 * g1 + 0.10 * g3) * (1.0 - 0.75 * orn) * (1.0 - 0.6 * couvert) * (1.0 - frange)
    q["terre"] = 0.08 * g2 + 0.50 * orn + 0.18 * couvert + 0.22 * frange * (0.5 + g1)
    q["aiguilles_de_pin"] = 0.45 * couvert * (0.6 + 0.4 * g2)
    q["herbe_seche"] = frange * (0.30 + 0.35 * g1) + 0.05 * couvert
    q["herbe_haute"] = frange * 0.12 * g3
    for k, v in q.items():
        p[k][sous] = p[k][sous] * (1.0 - m) + np.clip(v, 0.0, 1.0) * m
    return {"emprises": len(polys), "surface_m2": round(float(nette.sum()) * tr.a ** 2),
            "parts_moyennes": {k: round(float(p[k][sous][nette].mean()), 3) for k in COUCHES}}


def marche(x, a, b):
    """0 sous a, 1 au-dessus de b, raccord doux entre les deux."""
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bruit(forme, maille_px, rng):
    """Champ aléatoire doux entre 0 et 1, de longueur d'onde `maille_px` points."""
    h, w = forme
    petit = rng.random((h // maille_px + 3, w // maille_px + 3)).astype(np.float32)
    grand = ndi.zoom(petit, maille_px, order=3)[:h, :w]
    lo, hi = np.percentile(grand[::7, ::7], [2, 98])
    return np.clip((grand - lo) / (hi - lo), 0.0, 1.0)


def bruit_rapide(forme, maille_px, rng):
    """Comme bruit(), interpolation linéaire (plus rapide sur toute la grille ; sert aux taches, sommées à trois échelles)."""
    h, w = forme
    petit = rng.random((h // maille_px + 3, w // maille_px + 3)).astype(np.float32)
    grand = ndi.zoom(petit, maille_px, order=1)[:h, :w]
    lo, hi = np.percentile(grand[::7, ::7], [2, 98])
    return np.clip((grand - lo) / (hi - lo), 0.0, 1.0)


def taches(p, poids_zone, rng):
    """Taches de matières (TACHES) : p (dict des couches, le fond étant 1 - somme) modifié sur place là où poids_zone > 0."""
    forme = poids_zone.shape
    noms = COUCHES + ["paillis"]
    fond = np.clip(1.0 - sum(p[k] for k in COUCHES), 0.0, 1.0)
    w = {}
    total = np.zeros(forme, np.float32)
    for k in noms:
        n = sum(a * bruit_rapide(forme, m, rng) for m, a in zip(TACHES["mailles_px"], TACHES["poids"]))
        n = (n - 0.5) / 0.25                                          # centré, à peu près réduit
        w[k] = (fond if k == "paillis" else p[k]) * np.exp(TACHES["gamma"] * np.clip(n, -2.5, 2.5)).astype(np.float32)
        total += w[k]
        del n
    total = np.maximum(total, 1e-6)
    # Renormaliser tire les petites parts vers le haut et les grandes vers le bas (la terre et les cailloux, minoritaires,
    # gagnaient 10 points au PK 1 917) : chaque matière est ramenée à sa part d'origine en moyenne sur une dizaine de
    # mètres (flou de TACHES["moyenne_px"]) ; les taches plus petites restent.
    s = TACHES["moyenne_px"]
    total2 = np.zeros(forme, np.float32)
    for k in noms:
        orig = fond if k == "paillis" else p[k]
        w[k] = w[k] / total
        w[k] *= ndi.gaussian_filter(orig, s) / np.maximum(ndi.gaussian_filter(w[k], s), 1e-4)
        total2 += w[k]
    total2 = np.maximum(total2, 1e-6)
    for k in COUCHES:
        p[k] = p[k] * (1.0 - poids_zone) + np.clip(w[k] / total2, 0.0, 1.0) * poids_zone
    return float((poids_zone > 0.5).mean())


def calage_street_view(p, dist, sur_route, lisere, x_axe, y_axe, pk_axe, tr, forme):
    """Parts du sol tirées vers le relevé Street View des bords (SV_BORDS), s'il existe. Rend un petit bilan."""
    f = RACINE / SV_BORDS["fichier"]
    if not f.exists():
        return {"lu": False, "raison": "relevé absent"}
    try:
        rel = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as ex:
        return {"lu": False, "raison": f"illisible : {ex}"}
    from scipy.spatial import cKDTree
    b0, b1 = SV_BORDS["bande_m"]
    ys, xs = np.nonzero((dist < b1) & ~sur_route)
    if not len(ys):
        return {"lu": False, "raison": "aucun point près de la chaussée"}
    X, Y = tr * (xs + 0.5, ys + 0.5)
    ia = cKDTree(np.column_stack([x_axe, y_axe])).query(np.column_stack([X, Y]))[1]
    i2 = np.minimum(ia + 1, len(x_axe) - 1)
    i1 = np.maximum(i2 - 1, 0)
    gauche = ((x_axe[i2] - x_axe[i1]) * (Y - y_axe[ia]) - (y_axe[i2] - y_axe[i1]) * (X - x_axe[ia])) > 0
    pk = pk_axe[ia]
    poids = (1.0 - marche(dist[ys, xs], b0, b1)) * (1.0 - lisere[ys, xs])
    corr = SV_BORDS["correspondance"]
    n_pts, n_px, inconnues = 0, 0, set()
    for pt in rel.get("points", []):
        p0 = float(pt["pk_m"])
        for cote in ("gauche", "droite"):
            c = pt.get(cote) or {}
            sol = c.get("sol") or {}
            if not sol:
                continue
            cible = {k: 0.0 for k in COUCHES + ["paillis"]}
            for k, v in sol.items():
                if k in corr:
                    cible[corr[k]] += float(v)
                else:
                    inconnues.add(k)
            s = sum(cible.values())
            if s <= 0:
                continue
            m = (pk >= p0) & (pk < p0 + 50.0) & (gauche == (cote == "gauche"))
            if not m.any():
                continue
            w = poids[m] * SV_BORDS["poids"] * float(c.get("confiance", 0.7))
            for k in COUCHES:
                v = p[k][ys[m], xs[m]]
                p[k][ys[m], xs[m]] = v * (1.0 - w) + (cible[k] / s) * w
            n_pts += 1
            n_px += int(m.sum())
    return {"lu": True, "bandes_cote": n_pts, "points_50cm": n_px, "pk_couverts": rel.get("pk_couverts"),
            "parts_inconnues": sorted(inconnues)}


def lire(nom, forme, bandes=None):
    with rasterio.open(RAW / nom) as d:
        a = d.read(bandes, out_shape=((len(bandes) if bandes else d.count),) + forme, resampling=Resampling.average)
        return a.astype(np.float32), d.bounds


def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(GRAINE)
    with rasterio.open(RAW / "mnt_lidarhd_50cm.tif") as d:
        mnt = d.read(1).astype(np.float32)
        tr, bornes, forme = d.transform, d.bounds, d.shape
    with rasterio.open(RAW / "mns_lidarhd_50cm.tif") as d:
        mnh = np.clip(d.read(1).astype(np.float32) - mnt, 0.0, 40.0)
    # pente du terrain : les talus taillés dans le rocher (une quarantaine de tronçons relevés sur la vidéo de
    # reconnaissances, surtout à gauche) sont des pentes raides ; elles reçoivent la matière « cailloux »
    gy, gx = np.gradient(np.where(np.isfinite(mnt), mnt, 0.0), tr.a)
    raide = ndi.gaussian_filter(marche(np.degrees(np.arctan(np.hypot(gx, gy))), PENTE_ROCHE[0], PENTE_ROCHE[1]), 1.0)
    # 11/12/2026 : versants tournés au nord, pour la mousse (MOUSSE). Les lignes vont vers le sud : un versant qui monte
    # vers le sud (gy > 0) regarde le nord.
    nord = ndi.gaussian_filter(np.clip(gy / np.maximum(np.hypot(gx, gy), 1e-3), 0.0, 1.0)
                               * marche(np.degrees(np.arctan(np.hypot(gx, gy))), *MOUSSE["pente_deg"]), 2.0).astype(np.float32)
    del mnt, gx, gy
    mnh[~np.isfinite(mnh)] = 0.0
    irc, _ = lire("ortho_irc_20cm.tif", forme, [1, 2])                      # proche infrarouge, rouge
    ndvi = (irc[0] - irc[1]) / np.maximum(irc[0] + irc[1], 1.0)
    rvb, _ = lire("ortho_20cm.tif", forme)
    clarte = 0.299 * rvb[0] + 0.587 * rvb[1] + 0.114 * rvb[2]
    # les photos ne couvrent que le couloir de la spéciale : ailleurs elles sont noires, et rien n'y est classé
    valide = ndi.binary_erosion((irc.sum(0) > 6.0) & (rvb.sum(0) > 9.0), iterations=2)
    del irc, rvb

    # couvert : arbres, garrigue, sol ouvert
    arbres = ndi.gaussian_filter(marche(mnh, 2.0, 5.0), 1.5)
    garrigue = ndi.gaussian_filter(marche(mnh, 0.4, 1.2), 1.0) * (1.0 - arbres)
    ouvert = np.clip(1.0 - arbres - garrigue, 0.0, 1.0)
    del mnh
    # seuils réglés sur ces photos-ci (8 bits, non étalonnées) : le sol nu y a un NDVI sous 0,05, les arbres autour
    # de 0,2 à 0,4 ; le calcaire nu a une clarté médiane de 128 sur 255
    vert = marche(ndi.gaussian_filter(ndvi, 1.0), NDVI_NU, NDVI_VERT)
    vigoureux = marche(ndvi, *NDVI_VIGOUREUX)
    clair = marche(ndi.gaussian_filter(clarte, 1.0), *CLARTE_CALCAIRE)
    del ndvi, clarte
    b1, b2 = bruit(forme, 12, rng), bruit(forme, 50, rng)                    # 6 m et 25 m
    melange = 0.6 * b1 + 0.4 * b2

    # Depuis le 13/11/2026 (data/reference/matieres_du_jeu.json) les six matières ne sont plus celles de Bollène :
    # le fond (« paillis ») est un sol pierreux clair, « herbe_haute » une herbe rase verte, « cailloux » de la roche
    # calcaire. Vu en jeu : sol anthracite et nu, herbe absente, alors que la réalité montre de la pierraille claire,
    # de la litière rousse et de l'herbe verte. Le calcaire nu passe donc surtout au fond pierreux, la roche est
    # gardée pour les affleurements et les pentes raides, et l'herbe verte est plus présente.
    p = {}
    # Relevé du sixième essai (13/11/2026 au soir) : « sol brun nu sous les pins », alors que la reconnaissance montre de
    # l'herbe, de la garrigue et de la pierraille claire entre les troncs. La litière d'aiguilles couvre donc moins, et
    # l'herbe se glisse sous les arbres ; le reste revient au fond pierreux clair.
    # (14/11/2026, test de la septième version : « versants beiges et nus » sous les arbres ; le fond pierreux, éclairci
    # pour les aires, ne doit pas y dominer : la litière couvre de nouveau l'essentiel du sol boisé)
    p["aiguilles_de_pin"] = arbres * (0.52 + 0.30 * melange) + garrigue * 0.18
    p["herbe_haute"] = ouvert * vert * (0.25 + 0.60 * vigoureux) + arbres * 0.10 * (1.0 - melange)
    p["herbe_seche"] = ouvert * vert * (0.75 - 0.60 * vigoureux) * (0.65 + 0.35 * b1) + garrigue * (0.30 + 0.15 * b2) + arbres * 0.14 * b1
    # Sol ouvert sans vert sur la photo (portage de Mazaugues - Rougiers, 11/12/2026). Rendu jusqu'ici en terre et surtout
    # en fond pierreux uni : au Grand Caunet, des bas-côtés « en photo de cailloux à plat » (capture du 11/12/2026). La
    # photo de l'IGN est d'été : l'herbe sèche et la garrigue rase du calcaire y ont un NDVI de sol nu.
    nu = ouvert * (1.0 - vert)
    p["herbe_seche"] += nu * SOL_OUVERT_NU["herbe_seche"] * (0.80 + 0.20 * b1)
    p["terre"] = nu * (1.0 - clair) * SOL_OUVERT_NU["terre_si_sombre"]
    p["cailloux"] = nu * clair * SOL_OUVERT_NU["dalle_si_clair"] * (0.7 + 0.3 * b2) + garrigue * 0.10 * (1.0 - b1)
    del nu
    # couvert des arbres dans la fenêtre de la zone de départ (mélange des aires de gravier, plus bas)
    inv = ~tr
    cz0, lz0 = (int(np.floor(v)) for v in inv * (ZD_FENETRE_L93[0], ZD_FENETRE_L93[3]))
    cz1, lz1 = (int(np.ceil(v)) for v in inv * (ZD_FENETRE_L93[2], ZD_FENETRE_L93[1]))
    fen_zd = (max(lz0, 0), min(lz1, forme[0]), max(cz0, 0), min(cz1, forme[1]))
    arbres_zd = arbres[fen_zd[0]:fen_zd[1], fen_zd[2]:fen_zd[3]].copy()
    couvert_haut, couvert_bas = arbres, garrigue                    # 11/12/2026 : pour les talus « éboulis » et la mousse
    del ouvert, vigoureux, melange                                  # vert, clair et b2 : encore pour l'accotement et les talus

    # Pentes raides : roche pour moitié seulement, terre et herbe sèche pour le reste. Relevé du quatrième essai
    # (13/11/2026) : des talus de terre étaient rendus en surfaces grises lisses « d'aspect rocheux », à la texture
    # étirée (la matière du sol est plaquée d'en haut : sur une pente, la roche s'étire).
    for k in COUCHES:
        p[k] *= (1.0 - 0.70 * raide)
    # Portage de La Sainte Baume et de Mazaugues - Rougiers (11/12/2026) : la pierraille des pentes raides n'est plus
    # donnée que là où le masque de roche nue la voit (scripts/outils/roche_nue.py, même grille que le MNT à 50 cm) ;
    # ailleurs, litière, herbe sèche et un peu de terre. Là où le masque voit la roche nue, rien ne change.
    f_nu = RACINE / "data" / "processed" / "roche_nue_50cm.tif"
    if f_nu.exists():
        with rasterio.open(f_nu) as d:
            nu = d.read(1).astype(np.float32)
        nu = nu if nu.shape == raide.shape else np.full(raide.shape, 1.0, np.float32)
    else:
        nu = np.full(raide.shape, 1.0, np.float32)
    p["cailloux"] += raide * (0.45 * nu + 0.06 * (1.0 - nu))
    p["terre"] += raide * (0.25 * nu + 0.05 * (1.0 - nu))
    p["herbe_seche"] += raide * 0.25 * (1.0 - nu)
    p["herbe_haute"] += raide * 0.06 * (1.0 - nu)
    p["aiguilles_de_pin"] += raide * 0.28 * (1.0 - nu)
    print(f"  pentes raides : part de roche nue moyenne {float((raide * nu).sum() / max(float(raide.sum()), 1e-6)):.2f} "
          f"(masque de roche nue {'lu' if f_nu.exists() else 'absent : tout compté nu'})")
    roche_nue = nu if f_nu.exists() else np.zeros(raide.shape, np.float32)     # 11/12/2026 : talus « éboulis », mousse
    del nu
    part_raide = float(raide.mean())

    # chaussée et accotement
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    g = np.array([[float(x["x_gauche"]), float(x["y_gauche"])] for x in r])
    d_ = np.array([[float(x["x_droite"]), float(x["y_droite"])] for x in r])
    quads = [Polygon([g[i], g[i + 1], d_[i + 1], d_[i]]).buffer(0) for i in range(len(g) - 1)]
    ruban = unary_union([q for q in quads if q.is_valid and not q.is_empty])
    sur_route = rasterize([(ruban, 1)], out_shape=forme, transform=tr, fill=0, all_touched=True, dtype="uint8").astype(bool)
    dist = ndi.distance_transform_edt(~sur_route) * tr.a                     # mètres jusqu'à la chaussée
    # Distance EXACTE au bord de la chaussée pour les pixels proches. Vu en jeu le 13/11/2026 (troisième version) : les
    # bords de l'asphalte « zigzaguent ». La distance ci-dessus part de la chaussée dessinée sur la grille de 50 cm ; le
    # liseré de pierraille, large d'un demi-pixel, suivait donc la grille en marches d'escalier au lieu de suivre le bord.
    import shapely
    from scipy.spatial import cKDTree
    ys, xs = np.nonzero(dist < 6.0)
    X, Y = tr * (xs + 0.5, ys + 0.5)
    bords = []
    for b in (g, d_):
        n = np.maximum(np.ceil(np.linalg.norm(np.diff(b, axis=0), axis=1) / 0.04).astype(int), 1)
        bords.append(np.vstack([b[i] + (b[i + 1] - b[i]) * (np.arange(n[i]) / n[i])[:, None] for i in range(len(b) - 1)]))
    d_bord = cKDTree(np.vstack(bords)).query(np.column_stack([X, Y]))[0]
    shapely.prepare(ruban)
    dedans = shapely.contains_xy(ruban, X, Y)
    dist[ys, xs] = np.where(dedans, 0.0, d_bord)
    sur_route[ys, xs] = dedans
    # Accotement (vidéo de reconnaissances) : un liseré de pierraille de 30 à 50 cm au ras de l'enrobé, puis une
    # bande d'herbe rase verte jusqu'à 2 ou 3 m, irrégulière, qui laisse la place à la roche sur les talus raides.
    lisere = np.where(sur_route, 1.0, 1.0 - marche(dist, ACCOTEMENT_LISERE_DE_M, ACCOTEMENT_LISERE_M)).astype(np.float32)
    herbe = (marche(dist, ACCOTEMENT_LISERE_DE_M, ACCOTEMENT_LISERE_M) * (1.0 - marche(dist, ACCOTEMENT_HERBE_M[0], ACCOTEMENT_HERBE_M[1]))
             * (0.85 + 0.15 * b1) * (1.0 - raide)).astype(np.float32)
    herbe[sur_route] = 0.0
    accot = np.maximum(lisere, herbe)
    dist_1m = dist[::2, ::2].copy()                                         # pour la carte de couleur, plus bas
    del b1                                  # dist et raide : encore pour les talus, la mousse et Street View (11/12/2026)
    for k in COUCHES:
        p[k] *= (1.0 - accot)                   # sous la chaussée et dans le liseré : le fond pierreux seul
    # 11/12/2026 : verte là où la photo voit de la végétation ; sur un accotement nu, herbe sèche, cailloux et terre
    vert_a = np.clip(ndi.gaussian_filter(vert, 1.5) * 1.3, 0.0, 1.0)
    p["herbe_haute"] += herbe * 0.95 * (0.25 + 0.75 * vert_a)
    p["herbe_seche"] += herbe * ACCOTEMENT_NU["herbe_seche"] * (1.0 - vert_a)
    p["cailloux"] += herbe * ACCOTEMENT_NU["cailloux"] * (1.0 - vert_a) * (0.4 + 0.6 * clair)
    p["terre"] += herbe * ACCOTEMENT_NU["terre"] * (1.0 - vert_a)
    del vert, vert_a

    # aires de terre et débouchés de pistes (data/reference/aires_et_pistes.json) : terre claire, ou le fond pierreux seul
    import regles_arbres
    emprises = regles_arbres.emprises_degagees(RACINE)
    for matiere in ("terre", "pierre", "sentier"):          # « sentier » : sentier étroit de l'IGN, en terre battue
        polys = [(g_, 1) for g_, m_ in emprises if m_ == matiere]
        if not polys:
            continue
        aire = ndi.gaussian_filter(rasterize(polys, out_shape=forme, transform=tr, fill=0, all_touched=True, dtype="uint8").astype(np.float32),
                                   0.7 if matiere == "sentier" else 1.2)
        aire[sur_route] = 0.0
        for k in COUCHES:
            p[k] *= (1.0 - aire)
        if matiere != "pierre":
            p["terre"] += (0.65 if matiere == "sentier" else 0.8) * aire
        else:
            # portage de Mazaugues - Rougiers (11/12/2026) : aires de gravier hors de la zone de départ (qui a son propre
            # mélange, ZD_FENETRE_L93) : roche calcaire et un peu d'herbe sèche, le fond pierreux garde le gravier fin
            aire[fen_zd[0]:fen_zd[1], fen_zd[2]:fen_zd[3]] = 0.0
            p["cailloux"] += AIRE_PIERRE["dalle"] * aire
            p["herbe_seche"] += AIRE_PIERRE["herbe_seche"] * aire
        del aire
    # aires de gravier de la zone de départ : plus de fond uni « bac à sable » (voir ZD_FENETRE_L93)
    bilan_zd = melange_aires_depart(p, emprises, forme, tr, sur_route, arbres_zd, fen_zd) if fen_zd[1] > fen_zd[0] and fen_zd[3] > fen_zd[2] else {}
    del arbres_zd

    # Talus de rocaille (parois_rocheuses.json, genre « eboulis », relus le 13/11/2026) : pierres, roche brisée et terre
    # claire. Le sol y est peint en pierraille mêlée de terre ; 16_paquet_unreal.py y sème des pierres calcaires.
    roc = regles_arbres.rocailles(RACINE)
    if roc:
        m_roc = ndi.gaussian_filter(rasterize([(g_, 1) for g_, _ in roc], out_shape=forme, transform=tr, fill=0, all_touched=True,
                                              dtype="uint8").astype(np.float32), 1.0)
        m_roc[sur_route] = 0.0
        # 11/12/2026 : pas de rocaille là où Street View voit un talus de terre bas sous l'herbe et la garrigue
        # (regles_arbres.talus_vegetalises : 1 000 m de bord à gauche) ; le sol y suit les règles générales et le relevé
        veg_sv = regles_arbres.talus_vegetalises(RACINE)
        if veg_sv:
            m_veg = ndi.gaussian_filter(rasterize([(g_, 1) for g_, _ in veg_sv], out_shape=forme, transform=tr, fill=0,
                                                  all_touched=True, dtype="uint8").astype(np.float32), 2.0)
            m_roc *= 1.0 - np.clip(m_veg * 1.5, 0.0, 1.0)
            del m_veg
        # sixième essai : « sol gris » sous de gros blocs, là où la reconnaissance montre de la terre ocre et du cailloutis
        # (onzième essai : « éboulis gris uniforme » là où le réel montre de la terre ocre ou brune : davantage de terre).
        # Jusqu'au 11/12/2026 : 80 % remplacés par 45 % de terre et 20 % de cailloux, partout pareil (captures k3 et k6 :
        # talus de terre grise uniforme). Désormais (TALUS_ROCAILLE) : un mélange qui suit les données, par plaques.
        t_ = TALUS_ROCAILLE
        rng_r = np.random.default_rng(GRAINE + 11)
        veg = np.clip(np.maximum(couvert_bas, 0.8 * couvert_haut), 0.0, 1.0)
        bancs = marche(0.6 * bruit_rapide(forme, 4, rng_r) + 0.4 * b2, 0.45, 0.70)          # bancs de roche, 2 m et 25 m
        plaques = bruit_rapide(forme, 6, rng_r)                                                # plaques de terre, 3 m
        mix = {"cailloux": (t_["cailloux"][0] + (t_["cailloux"][1] - t_["cailloux"][0]) * np.maximum(roche_nue, bancs))
                           * (1.0 - 0.45 * veg) * (0.75 + 0.25 * clair),
               "terre": (t_["terre"][0] + (t_["terre"][1] - t_["terre"][0]) * plaques) * (1.0 - 0.6 * veg) * (1.0 - 0.6 * roche_nue),
               "herbe_seche": t_["herbe_seche"][0] + t_["herbe_seche"][1] * couvert_bas * (1.0 - roche_nue),
               "aiguilles_de_pin": t_["litiere"][0] + (t_["litiere"][1] - t_["litiere"][0]) * couvert_haut,
               "herbe_haute": t_["mousse"] * nord * (1.0 - roche_nue)}
        for k in COUCHES:
            p[k] = p[k] * (1.0 - t_["remplace"] * m_roc) + mix[k] * t_["remplace"] * m_roc
        part_roc = {k: round(float((mix[k] * m_roc).sum() / max(float(m_roc.sum()), 1e-6)), 3) for k in COUCHES}
        print(f"  talus « éboulis » : {len(roc)} emprises ; mélange moyen {json.dumps(part_roc, ensure_ascii=False)}")
        del m_roc, mix, bancs, plaques, veg
    else:
        part_roc = {}

    # 11/12/2026 : relevé Street View des bords (SV_BORDS), s'il existe
    bilan_sv = calage_street_view(p, dist, sur_route, lisere,
                                  np.array([float(x["x_axe"]) for x in r]), np.array([float(x["y_axe"]) for x in r]),
                                  np.array([float(x["pk_m"]) for x in r]), tr, forme)
    print(f"  relevé Street View des bords : {json.dumps(bilan_sv, ensure_ascii=False)}")
    # 11/12/2026 : mousse (herbe rase verte) au nord et sous le couvert, hors roche nue et pentes raides (MOUSSE)
    mousse = (MOUSSE["part"] * nord * (1.0 - MOUSSE["couvert"] + MOUSSE["couvert"] * couvert_haut) * (1.0 - roche_nue)
              * (1.0 - raide) * (1.0 - accot) * valide).astype(np.float32)
    p["herbe_haute"] += mousse
    part_mousse = round(float(mousse[valide].mean()), 4)
    del mousse, nord, couvert_bas, roche_nue
    # 11/12/2026 : taches de matières (TACHES) près de la route, au lieu de fondus uniformes
    trop = np.maximum(sum(p.values()), 1.0)
    for k in COUCHES:
        p[k] = p[k] / trop
    del trop
    zone_t = ((1.0 - marche(dist, TACHES["portee_m"], 2.0 * TACHES["portee_m"])) * (1.0 - lisere) * (1.0 - 0.5 * herbe)
              * ~sur_route).astype(np.float32)
    part_taches = taches(p, zone_t, np.random.default_rng(GRAINE + 13))
    del zone_t, dist, raide, clair, b2, couvert_haut, arbres, garrigue

    # hors des photos : le mélange de sous-bois, faute de mieux (peu de terrain s'y trouve)
    for k in COUCHES:
        p[k] = np.where(valide, p[k], (herbe * 0.85 if k == "herbe_haute" else 0.0)
                        + (1.0 - accot) * (0.45 if k == "aiguilles_de_pin" else 0.0)).astype(np.float32)
    total = sum(p.values())
    trop = np.maximum(total, 1.0)
    for k in COUCHES:
        p[k] = np.clip(p[k] / trop, 0.0, 1.0)
    paillis = np.clip(1.0 - sum(p.values()), 0.0, 1.0)
    parts = {"paillis": float(paillis[valide].mean()), **{k: float(p[k][valide].mean()) for k in COUCHES}}

    np.savez_compressed(OUT / "proportions_l93.npz", **{k: np.round(p[k] * 255).astype(np.uint8) for k in COUCHES})
    # photo couleur moyennée à 1 m, pour la carte de couleur
    forme1 = (forme[0] // 2, forme[1] // 2)
    rvb1, _ = lire("ortho_20cm.tif", forme1)
    noir = rvb1.sum(0) <= 9.0                 # hors photo : la couleur des environs, très adoucie, puis la moyenne
    if noir.any():
        poids = (~noir).astype(np.float32)
        voisin = ndi.gaussian_filter(poids, 40.0)
        moyenne = rvb1[:, ~noir].mean(1)
        part = np.clip(voisin / 0.05, 0.0, 1.0)
        for k in range(3):
            flou = ndi.gaussian_filter(rvb1[k] * poids, 40.0) / np.maximum(voisin, 1e-3)
            rvb1[k] = np.where(noir, flou * part + moyenne[k] * (1.0 - part), rvb1[k])
    # Là où l'étape 14 a produit une dalle de sol, sa couleur remplace la photo : sous les arbres, la photo montre les
    # houppiers, sombres, alors que la dalle porte un sol reconstruit (aiguilles, litière, cailloux). Vu en jeu le
    # 12/11/2026 : teinté par les houppiers, le sol sous les arbres était anthracite au lieu d'une terre claire.
    sol14 = np.zeros(forme1, bool)
    f14 = RACINE / "data" / "processed" / "textures_sol.json"
    if f14.exists():
        pas1 = tr.a * 2
        for d in json.loads(f14.read_text(encoding="utf-8"))["dalles"]:
            src14 = RACINE / "modele" / d["couleur"]
            if not src14.exists():
                continue
            em, cz = d["emprise_l93"], d["dalle_l93"]
            n14 = int(round((em[2] - em[0]) / pas1))
            im = np.asarray(Image.open(src14).convert("RGB").resize((n14, n14), Image.BOX), np.float32)
            c0, r0 = int(round((cz[0] - em[0]) / pas1)), int(round((em[3] - cz[3]) / pas1))
            nc, nr = int(round((cz[2] - cz[0]) / pas1)), int(round((cz[3] - cz[1]) / pas1))
            col, lig = int(round((cz[0] - bornes.left) / pas1)), int(round((bornes.top - cz[3]) / pas1))
            if col < 0 or lig < 0 or col + nc > forme1[1] or lig + nr > forme1[0]:
                continue
            rvb1[:, lig:lig + nr, col:col + nc] = im[r0:r0 + nr, c0:c0 + nc].transpose(2, 0, 1)
            sol14[lig:lig + nr, col:col + nc] = True
    # près de la chaussée : couleur des abords adoucie au lieu de la photo (CARTE_BORD_M)
    d1 = np.full(forme1, 1e3, np.float32)
    h_, w_ = min(forme1[0], dist_1m.shape[0]), min(forme1[1], dist_1m.shape[1])
    d1[:h_, :w_] = dist_1m[:h_, :w_]
    del dist_1m
    anneau = ((d1 >= CARTE_ANNEAU_M[0]) & (d1 <= CARTE_ANNEAU_M[1]) & ~noir).astype(np.float32)
    voisin = ndi.gaussian_filter(anneau, 4.0)
    part_bord = (1.0 - marche(d1, *CARTE_BORD_M)) * np.clip(voisin / 0.03, 0.0, 1.0) * (~noir)
    for k in range(3):
        abords = ndi.gaussian_filter(rvb1[k] * anneau, 4.0) / np.maximum(voisin, 1e-4)
        rvb1[k] = rvb1[k] * (1.0 - part_bord) + abords * part_bord
    part_carte_bord = round(float((part_bord > 0.5).mean()), 4)
    del anneau, voisin, part_bord
    # 11/12/2026 : teintes des matières près de la route (CARTE_TEINTES), à la clarté locale de la carte, et bruit de
    # clarté et de chaleur : plus d'aplat uniforme sur les talus et les bas-côtés
    ct = CARTE_TEINTES
    h1, w1 = forme1
    pal = np.zeros((3, h1, w1), np.float32)
    fond1 = np.ones((h1, w1), np.float32)
    for k in COUCHES:
        pk1 = p[k][::2, ::2][:h1, :w1]
        fond1 -= pk1
        pal += np.array(ct["palette"][k], np.float32)[:, None, None] * pk1[None]
    pal += np.array(ct["palette"]["paillis"], np.float32)[:, None, None] * np.clip(fond1, 0.0, 1.0)[None]
    del fond1
    lum = lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]                 # noqa: E731
    l_carte = ndi.gaussian_filter(lum(rvb1), 12.0)
    l_pal = ndi.gaussian_filter(lum(pal), 12.0)
    pal *= (l_carte / np.maximum(l_pal, 1.0))[None]
    rng_c = np.random.default_rng(GRAINE + 17)
    b_cl = 0.6 * bruit_rapide(forme1, 8, rng_c) + 0.4 * bruit_rapide(forme1, 30, rng_c) - 0.5     # clarté, 8 et 30 m
    b_ch = bruit_rapide(forme1, 20, rng_c) - 0.5                                                   # chaleur, 20 m
    a_t = (ct["part"] * (1.0 - marche(d1, *ct["portee_m"])) * (~noir)).astype(np.float32)
    gain_t = 1.0 + 2.0 * ct["bruit"][0] * b_cl
    chaud = np.stack([1.0 + 2.0 * ct["bruit"][1] * b_ch, np.ones_like(b_ch), 1.0 - 2.0 * ct["bruit"][1] * b_ch])
    for k in range(3):
        rvb1[k] = rvb1[k] * (1.0 - a_t) + pal[k] * a_t
        rvb1[k] *= 1.0 + (gain_t * chaud[k] - 1.0) * (a_t / ct["part"])
    part_carte_teintes = round(float((a_t > 0.5 * ct["part"]).mean()), 4)
    ecart_teinte_bord = round(float(np.std(lum(rvb1)[(d1 > 0.5) & (d1 < 12.0) & ~noir])), 1)
    del pal, l_carte, l_pal, b_cl, b_ch, a_t, gain_t, chaud, d1
    np.save(OUT / "couleur_1m.npy", np.clip(rvb1, 0, 255).astype(np.uint8).transpose(1, 2, 0))
    np.save(OUT / "couleur_1m_sol14.npy", sol14)
    moyenne_valide = [round(float(v), 1) for v in rvb1[:, ~noir].mean(1)]

    # aperçu : matière dominante, 2 m par point
    pas = 4
    piles = np.stack([paillis[::pas, ::pas]] + [p[k][::pas, ::pas] for k in COUCHES], -1)
    teintes = np.array([COULEURS_APERCU["paillis"]] + [COULEURS_APERCU[k] for k in COUCHES], np.float32)
    Image.fromarray(np.clip(piles @ teintes, 0, 255).astype(np.uint8)).save(OUT / "apercu_matieres.jpg", quality=88)

    bilan = {"description": "proportions des matières de sol du jeu, par point de 50 cm (scripts/15b_sols_du_jeu.py)",
             "emprise_l93": [bornes.left, bornes.bottom, bornes.right, bornes.top], "pas_m": tr.a,
             "lignes_colonnes": list(forme), "origine": "coin haut gauche = (x min, y max) ; ligne vers le sud",
             "couches": COUCHES, "matiere_de_fond": "paillis (matière 1 du jeu) = 1 - somme des couches",
             "parts_moyennes": {k: round(v, 3) for k, v in parts.items()},
             "couleur_1m": {"fichier": "couleur_1m.npy", "pas_m": tr.a * 2, "moyenne_rvb_dans_les_photos": moyenne_valide,
                            "hors_photo": "couleur des environs adoucie sur 40 m, puis moyenne générale",
                            "part_tiree_des_dalles_de_sol_de_l_etape_14": round(float(sol14.mean()), 3),
                            "bord_de_chaussee": {"remplace_jusqu_a_m": list(CARTE_BORD_M), "anneau_m": list(CARTE_ANNEAU_M),
                                                 "part_remplacee": part_carte_bord}},
             "part_couverte_par_les_photos": round(float(valide.mean()), 3),
             "seuils": {"ndvi_sol_nu": NDVI_NU, "ndvi_vert": NDVI_VERT, "ndvi_vigoureux": list(NDVI_VIGOUREUX),
                        "clarte_calcaire": list(CLARTE_CALCAIRE)},
             "pente_roche_deg": list(PENTE_ROCHE), "part_de_pentes_raides": round(part_raide, 3),
             "accotement_m": ACCOTEMENT_M, "graine": GRAINE,
             "aires_de_gravier_de_la_zone_de_depart": bilan_zd,
             "abords_11_12_2026": {"talus_eboulis_melange_moyen": part_roc, "mousse_part_moyenne": part_mousse,
                                   "part_en_taches": round(part_taches, 4), "releve_street_view": bilan_sv,
                                   "carte_teintes_part": part_carte_teintes, "ecart_de_clarte_carte_0_12m": ecart_teinte_bord,
                                   "reglages": {"talus": TALUS_ROCAILLE, "taches": TACHES, "mousse": MOUSSE,
                                                "carte": {k: v for k, v in CARTE_TEINTES.items() if k != "palette"}}},
             "duree_s": round(time.time() - t0)}
    (OUT / "sols_jeu.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(bilan["parts_moyennes"], ensure_ascii=False), f"; {bilan['duree_s']} s")


if __name__ == "__main__":
    main()
