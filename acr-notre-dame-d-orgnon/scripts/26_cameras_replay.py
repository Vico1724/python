"""Étape 26 - Place des 37 caméras de replay (caméras TV) : un endroit d'où chacune voit sa portion de route.

Pourquoi (11/12/2026) : retour du directeur après essai du replay, « pas mal de caméras sont obstruées par la
végétation ». La retouche 0016 d'acr-ref posait chaque caméra au PK de la spéciale d'origine, à quelques mètres du
bord et 2 à 4 m au-dessus du sol, sans regarder ce qu'il y a entre elle et la route.

Entrées :
  - Z:/acrxs/construction/ajout_acrxsnotredamedorgnon/stage-notredamedorgnon.report.json, cell.replay_cameras :
    start_line_s_m et, par caméra, name, s_m, lateral_m (+ = à droite du sens de la course), above_m, trigger_s_m.
    s = distance le long de notre axe depuis son premier point ; PK = s - start_line_s_m (à un ou deux mètres près).
  - data/processed/chaussee_precise.csv (07) : axe et bords de chaussée (scripts/mobilier.py, Route) ;
  - data/processed/mnt_couloir_1m.tif : terrain, avec le parking aplani (scripts/aplanissements.py) ;
  - paquet_unreal/instances/{arbres,arbustes,garrigue,versants}/*.csv (16) : la végétation réellement posée dans le
    décor (herbes et rocaille, trop basses, et mobilier sont ignorés) ; repère Unreal du manifeste :
    UE_cm = 100 * (x - x0, y0 - y, z - z0).

Méthode, par caméra :
  - sa portion : de son déclencheur (trigger_s_m) à celui de la caméra suivante (la dernière va jusqu'au bout de la
    route, PK 7377) ; cibles = points de l'axe tous les 5 m de la portion, à 1 m au-dessus de la chaussée ;
  - végétation : chaque plante est un cylindre vertical ; arbres (pins, érables, oliviers) = fût fin de 0,3 m jusqu'à
    40 % de la hauteur (30 % pour l'olivier) puis houppier du diamètre du fichier ; buissons, cyprès et chênes verts
    (maillages Boxthorn, Willow, Cypress) = cylindre plein depuis le sol ; diamètre absent = 0,6 x hauteur. Les
    cylindres sont tramés sur une grille locale de 0,5 m en deux couches (« bas » : buissons et fûts ; « houppiers »),
    chaque maille gardant l'intervalle d'altitude occupé ;
  - ligne de vue de la caméra à une cible : échantillonnée tous les 0,4 m ; coupée si un échantillon tombe dans
    l'intervalle d'une couche de sa maille, ou à moins de 0,3 m au-dessus du terrain (hors des 2 derniers mètres de
    chaque bout : la cible est sur la chaussée, la caméra au-dessus de son pied) ;
  - candidats : PK de la portion tous les 10 m (plus le PK actuel), deux côtés, 1,5 à 7,5 m au-delà du bord
    (pas de 1,5 m), 2,5 à 8,5 m au-dessus du sol (pas de 1,5 m) ; écartés s'ils sont à moins de 0,5 m d'un cylindre
    de plante, ou à moins de 1 m d'une chaussée (lacets : l'autre branche de la route) ;
  - note = nombre de cibles visibles à moins de 120 m (une caméra TV filme un tronçon, pas un kilomètre). Sont
    considérés comme à égalité les candidats à 5 % (au moins 1 point) de la meilleure note ; parmi eux on préfère la
    première moitié de la portion (la caméra y prend la main), puis la meilleure note, la hauteur la plus basse, le
    plus petit décalage, la plus courte distance à la place actuelle.
  - « avant » : la même note pour la caméra à sa place actuelle (s_m, lateral_m depuis l'axe, above_m au-dessus du sol).

Sortie : data/processed/cameras_replay.json
  {"note": ..., "cameras": {"TvCamera5": {"position": [X, Y, Z], "pk_m", "cote", "decalage_m", "hauteur_m",
   "visibles", "cibles", ...}}} ; position dans le repère de l'IR de la spéciale (09_export_stage_ir.py, vers_ir) :
  mètres, X = x_L93 - x0, Y = altitude NGF, Z = -(y_L93 - y0), (x0, y0) = axe au PK 0 (08_modele_3d.repere).
  Le repère est vérifié sur la ligne de départ d'export/stage_ir/notre_dame_d_orgnon/stage.json (timing[0].position).

Usage : python scripts/26_cameras_replay.py [--rapport <stage-notredamedorgnon.report.json>]
"""
import argparse
import csv
import importlib
import json
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aplanissements  # noqa: E402
from mobilier import Route  # noqa: E402

M08 = importlib.import_module("08_modele_3d")
M09 = importlib.import_module("09_export_stage_ir")      # vers_ir : même passage Lambert-93 -> IR que l'export

RACINE = Path(__file__).resolve().parents[1]
RAPPORT = Path("Z:/acrxs/construction/ajout_acrxsnotredamedorgnon/stage-notredamedorgnon.report.json")
INSTANCES = RACINE / "paquet_unreal" / "instances"
GROUPES = ("arbres", "arbustes", "garrigue", "versants", "reelles", "broussailles", "troncs")      # NDO : plus les vraies plantes du bord (10b)
SORTIE = RACINE / "data" / "processed" / "cameras_replay.json"
STAGE = RACINE / "export" / "stage_ir" / "notre_dame_d_orgnon" / "stage.json"

PK_FIN = None               # NDO : bout de la route, lu dans la chaussée
HOTE = RACINE / "data" / "reference" / "cameras_hote.json"      # NDO : caméras du niveau hôte, quand le rapport de construction n'existe pas encore
# NDO : caméra de la ligne de départ, demandée par le directeur : 4,5 m de haut, 6 m du bord, voiture entière, ni horloge ni rubalise devant
DEPART = {"hauteur_m": 4.5, "decalage_m": 6.0, "pk": (-14.0, 24.0), "voiture_pk": (-4.4, 0.0), "zoom_des_le_pk": -45.0, "part_image": 0.34}
PAS_CIBLES = 5.0            # m entre deux cibles
HAUTEUR_CIBLE = 1.0         # m au-dessus de la chaussée
PORTEE = 120.0              # m : cibles comptées autour de la caméra
PAS_PK = 10.0
# 11/12/2026, essai du directeur (« parfois trop zoomées ou trop hautes ») : à 1,5 m du bord la voiture passait à
# 3 m de l'objectif, et jusqu'à 8,5 m de haut la caméra plongeait sur le toit. Recul de 3 m au moins, hauteur
# plafonnée par rapport à la chaussée (un talus qui monte porte la caméra, sans la rehausser encore de 8 m).
DECALAGES = np.arange(3.0, 10.0, 1.5)       # au-delà du bord de chaussée
HAUTEURS = np.array([1.8, 2.5, 3.5, 4.5])   # au-dessus du sol
DECALAGES_SERRES, PART_FAIBLE = (2.0, 2.5), 0.4     # NDO : seulement si aucune place plus reculée ne voit 40 % de la portion
HAUTEUR_ROUTE_MAX = 5.5                     # m au-dessus du bord de chaussée le plus proche
# zoom : focale proportionnelle à la distance caméra-voiture, pour que la voiture (4,2 m) occupe environ le quart
# de la largeur de l'image (capteur de 23,76 mm : 115 mm donnent 11,8° dans la cellule de Hafren)
CAPTEUR_MM, LONGUEUR_VOITURE, PART_IMAGE = 23.76, 4.2, 0.25
FOCALE_MIN, FOCALE_MAX = 18.0, 120.0


def focale(d):
    return np.clip(PART_IMAGE * CAPTEUR_MM * np.asarray(d) / LONGUEUR_VOITURE, FOCALE_MIN, FOCALE_MAX)


def rampes_de_zoom(p, deb, fin, n, route, s0):
    """n rampes [s début, s fin, focale début, focale fin] (s = abscisse acr-ref en m = PK + s0) qui suivent la
    distance de la caméra p (L93) à la voiture : on resserre en approche, on élargit au plus près, on resserre en
    s'éloignant. Les bornes : début de portion, point le plus proche, fin de portion (puis milieux des plus longs)."""
    pk = np.arange(deb, fin + 1e-6, 1.0)
    A = np.column_stack([np.interp(pk, route.pk, route.A[:, k]) for k in range(3)])
    d = np.linalg.norm(A - p, axis=1)
    bornes = [deb, fin]
    pm = float(pk[int(np.argmin(d))])
    if n >= 2 and deb + 5 < pm < fin - 5:
        bornes.insert(1, pm)
    while len(bornes) < n + 1:
        k = int(np.argmax(np.diff(bornes)))
        bornes.insert(k + 1, (bornes[k] + bornes[k + 1]) / 2)
    while len(bornes) > n + 1:
        bornes.pop(1 if len(bornes) > 2 else 0)
    f = focale(np.interp(bornes, pk, d))
    return [[round(bornes[k] + s0, 2), round(bornes[k + 1] + s0, 2), round(float(f[k]), 1), round(float(f[k + 1]), 1)]
            for k in range(n)]
DEGAGEMENT = 0.5            # m entre la caméra et une plante
DEGAGEMENT_ROUTE = 1.0      # m entre la caméra et le bord d'une chaussée
MAILLE = 0.5                # m : grille de la végétation
PAS_VISEE = 0.4             # m entre deux échantillons d'une ligne de vue
MARGE_SOL = 0.3             # m au-dessus du terrain
BOUTS_SANS_SOL = 2.0        # m à chaque bout d'une visée où le terrain n'est pas testé
RAYON_VEGETATION = 150.0    # m autour de la route
TOLERANCE = 0.05            # égalité de note
FUT = {"Olivetree": 0.3, "AleppoPine": 0.4, "Blackmaple": 0.4, "Blackpine": 0.4}   # sinon cylindre plein


# --- données ---------------------------------------------------------------------------
def lire_vegetation(arbre_axe):
    """Cylindres (x, y, rayon, z_bas, z_haut, couche) en Lambert-93 ; couche 0 = bas, 1 = houppier."""
    rep = json.loads((RACINE / "paquet_unreal" / "manifeste.json").read_text(encoding="utf-8"))["repere"]
    x0, y0, z0 = (float(v) for v in re.findall(r"\d+\.\d+", rep["depuis_lambert93"]))   # « 100 * (x - x0, y0 - y, z - z0) »
    morceaux, n_plantes = [], 0
    for g in GROUPES:
        for f in sorted((INSTANCES / g).glob("*.csv")):
            with open(f, encoding="utf-8") as h:
                r = list(csv.DictReader(h))
            if not r:
                continue
            x = np.array([float(e["x_cm"]) for e in r]) / 100 + x0
            y = y0 - np.array([float(e["y_cm"]) for e in r]) / 100
            z = np.array([float(e["z_cm"]) for e in r]) / 100 + z0
            hh = np.array([float(e["hauteur_voulue_m"]) for e in r])
            cle = "diametre_houppier_m" if "diametre_houppier_m" in r[0] else "diametre_m"
            d = np.array([float(e[cle]) if e.get(cle) else 0.6 * v for e, v in zip(r, hh)])
            pres = arbre_axe.query(np.column_stack([x, y]), distance_upper_bound=RAYON_VEGETATION)[0] < np.inf
            x, y, z, hh, d = x[pres], y[pres], z[pres], hh[pres], d[pres]
            n_plantes += len(x)
            fut = 0.0 if g in ("reelles", "broussailles", "troncs") else next((v for k, v in FUT.items() if k in f.stem), 0.0)
            if g in ("reelles", "broussailles"):                 # NDO : morceaux de feuillage réels, pleins seulement au cœur
                z, hh, d = z + 0.12 * hh, 0.8 * hh, 0.8 * d
            elif g == "troncs":
                d = np.full_like(d, 0.4)
            if fut > 0:
                morceaux.append(np.column_stack([x, y, np.full_like(x, 0.15), z, z + fut * hh, np.zeros_like(x)]))
                morceaux.append(np.column_stack([x, y, d / 2, z + fut * hh, z + hh, np.ones_like(x)]))
            else:
                morceaux.append(np.column_stack([x, y, d / 2, z, z + hh, np.zeros_like(x)]))
    morceaux.append(objets_du_bord())                           # NDO : véhicules, tentes, panneaux, horloge et poteaux
    return np.vstack(morceaux), n_plantes, (x0, y0, z0)


def objets_du_bord():
    """NDO : cylindres des objets posés au bord de la route (mobilier.py), des rubalises et des personnages."""
    import mobilier
    types, L = mobilier.charger()["types"], []
    for o in mobilier.objets()[0]:
        b = types.get(o["type"], {}).get("bornes_cm") if isinstance(types.get(o["type"]), dict) else None
        if not b:
            continue
        e = float(o.get("echelle") or 1.0) / 100.0; (ax, ay, az), (bx, by, bz) = b["min"], b["max"]
        a = math.radians(math.degrees(math.atan2(o["dir"][1], o["dir"][0])) - float(o.get("lacet_relatif_deg") or 0.0)); lx, ly = (bx - ax) * e, (by - ay) * e
        n = max(1, int(math.ceil(max(lx, ly) / max(min(lx, ly), 0.5)))); t = (np.arange(n) + 0.5) / n - 0.5
        ux, uy = ((math.cos(a), math.sin(a)), lx) if lx >= ly else ((math.sin(a), -math.cos(a)), ly)
        for k in t:                                             # un objet long (fourgon, tente) : plusieurs cylindres en file
            L.append((o["x"] + ux[0] * k * uy, o["y"] + ux[1] * k * uy, max(min(lx, ly) / 2, 0.06), o["z_sol"] + az * e, o["z_sol"] + bz * e, 0))
    for p in mobilier.personnages():
        L.append((p["x"], p["y"], 0.35, p["z_sol"], p["z_sol"] + 1.85, 0))
    f = RACINE / "data" / "reference" / "releve_course.json"; r = Route()
    for q in json.loads(f.read_text(encoding="utf-8")).get("rubalises", []) if f.exists() else []:
        a, b = q.get("pk_debut_m", q.get("pk", [None])[0] if isinstance(q.get("pk"), list) else None), q.get("pk_fin_m", q.get("pk", [None, None])[-1] if isinstance(q.get("pk"), list) else None)
        if a is None or b is None:
            continue
        for s in np.arange(a, b + 0.1, 0.5):
            x, y, z, _ = r.point(float(s), q["cote"], float(q.get("decalage_m", 1.0))); L.append((x, y, 0.1, z, z + 1.05, 0))
    return np.array(L, float).reshape(-1, 6)


class Terrain:
    """MNT du couloir (1 m), parking aplani ; lecture vectorisée bilinéaire, -inf hors du modèle."""
    def __init__(self):
        with rasterio.open(RACINE / "data" / "processed" / "mnt_couloir_1m.tif") as s:
            a = s.read(1).astype(np.float64)
            self.t, nd = s.transform, s.nodata
        a[(a == nd) | ~np.isfinite(a)] = -np.inf
        for zn in aplanissements.zones():
            b = zn["large"].bounds
            c0, l0 = ~self.t * (b[0], b[3])
            c1, l1 = ~self.t * (b[2], b[1])
            l0, l1, c0, c1 = max(int(l0) - 1, 0), int(l1) + 2, max(int(c0) - 1, 0), int(c1) + 2
            ii, jj = np.indices(a[l0:l1, c0:c1].shape)
            xs, ys = self.t.c + (jj + c0 + 0.5) * self.t.a, self.t.f + (ii + l0 + 0.5) * self.t.e
            bloc = a[l0:l1, c0:c1]
            ok = np.isfinite(bloc)
            bloc[ok] = aplanissements.aplanir(xs[ok], ys[ok], bloc[ok])
        self.a = a

    def z(self, x, y):
        c = (np.asarray(x) - self.t.c) / self.t.a - 0.5
        l = (np.asarray(y) - self.t.f) / self.t.e - 0.5
        c0, l0 = np.floor(c).astype(int), np.floor(l).astype(int)
        dedans = (c0 >= 0) & (l0 >= 0) & (c0 + 1 < self.a.shape[1]) & (l0 + 1 < self.a.shape[0])
        c0, l0 = np.clip(c0, 0, self.a.shape[1] - 2), np.clip(l0, 0, self.a.shape[0] - 2)
        fc, fl = c - c0, l - l0
        a = self.a
        v = (a[l0, c0] * (1 - fc) * (1 - fl) + a[l0, c0 + 1] * fc * (1 - fl) + a[l0 + 1, c0] * (1 - fc) * fl
             + a[l0 + 1, c0 + 1] * fc * fl)
        return np.where(dedans & np.isfinite(v), v, -np.inf)


class Grille:
    """Végétation tramée sur une emprise locale : par maille et par couche, [z_bas, z_haut] occupé."""
    def __init__(self, cyl, xmin, ymin, xmax, ymax):
        self.x0, self.y0 = xmin, ymin
        self.nx, self.ny = int((xmax - xmin) / MAILLE) + 1, int((ymax - ymin) / MAILLE) + 1
        self.lo = np.full((2, self.ny, self.nx), np.inf, np.float32)
        self.hi = np.full((2, self.ny, self.nx), -np.inf, np.float32)
        r_max = float(cyl[:, 2].max()) if len(cyl) else 0.0
        sel = ((cyl[:, 0] > xmin - r_max) & (cyl[:, 0] < xmax + r_max) & (cyl[:, 1] > ymin - r_max)
               & (cyl[:, 1] < ymax + r_max))
        c = cyl[sel]
        ix, iy = np.floor((c[:, 0] - xmin) / MAILLE).astype(int), np.floor((c[:, 1] - ymin) / MAILLE).astype(int)
        r_eff = np.maximum(c[:, 2], 0.25)
        n_m = np.ceil(r_eff / MAILLE).astype(int)
        for n in np.unique(n_m):
            g = n_m == n
            for di in range(-n, n + 1):
                for dj in range(-n, n + 1):
                    # centre de la maille voisine à moins de r_eff du centre de la plante
                    cx = xmin + (ix[g] + di + 0.5) * MAILLE - c[g, 0]
                    cy = ymin + (iy[g] + dj + 0.5) * MAILLE - c[g, 1]
                    k = np.hypot(cx, cy) <= r_eff[g] + 0.5 * MAILLE * 0.7071
                    jx, jy = ix[g][k] + di, iy[g][k] + dj
                    ok = (jx >= 0) & (jy >= 0) & (jx < self.nx) & (jy < self.ny)
                    cc = c[g][k][ok]
                    lay = cc[:, 5].astype(int)
                    np.minimum.at(self.lo, (lay, jy[ok], jx[ok]), cc[:, 3].astype(np.float32))
                    np.maximum.at(self.hi, (lay, jy[ok], jx[ok]), cc[:, 4].astype(np.float32))

    def bloque(self, x, y, z):
        ix, iy = np.floor((x - self.x0) / MAILLE).astype(int), np.floor((y - self.y0) / MAILLE).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < self.nx) & (iy < self.ny)
        ix, iy = np.where(ok, ix, 0), np.where(ok, iy, 0)
        b = np.zeros(x.shape, bool)
        for lay in (0, 1):
            b |= (z >= self.lo[lay, iy, ix]) & (z <= self.hi[lay, iy, ix])
        return b & ok


def visibles(cam, cibles, grille, terrain):
    """Masque des cibles (m, 3) vues depuis cam (3,) : ni plante ni terrain sur la ligne de vue."""
    d = cibles - cam
    L = np.hypot(d[:, 0], d[:, 1])
    n = int(np.ceil(L.max() / PAS_VISEE)) + 1
    s = np.arange(n) * PAS_VISEE                                    # distance en plan depuis la caméra
    t = s[None, :] / np.maximum(L[:, None], 1e-6)
    valide = t <= 1.0
    tt = np.minimum(t, 1.0)
    x, y, z = (cam[k] + tt * d[:, k:k + 1] for k in range(3))
    vu = ~(grille.bloque(x, y, z) & valide & (s[None, :] > DEGAGEMENT * 0.5)
           & ((L[:, None] - s[None, :]) > 0.3)).any(axis=1)
    sol = valide & (s[None, :] > BOUTS_SANS_SOL) & ((L[:, None] - s[None, :]) > BOUTS_SANS_SOL)
    zt = terrain.z(x[sol], y[sol])
    bas = np.zeros(x.shape, bool)
    bas[sol] = z[sol] < zt + MARGE_SOL
    return vu & ~bas.any(axis=1)


def camera_de_depart(route, terrain, cyl, libre, hors_route, deb, fin, n_rampes, s0):
    """NDO : caméra de la ligne de départ (DEPART). Rend (place, PK, côté, coins de la voiture vus, rampes de zoom) ou None."""
    def axe(pk, lat=0.0, h=0.0):
        A = np.array([np.interp(pk, route.pk, route.A[:, k]) for k in range(3)]); T = np.array([np.interp(pk, route.pk, route.T[:, k]) for k in range(2)]); T /= np.linalg.norm(T)
        return A + np.array([lat * T[1], -lat * T[0], h]), T
    p0, p1 = DEPART["voiture_pk"]
    coins = np.array([axe(pk, lat, h)[0] for pk in (p0, (p0 + p1) / 2, p1) for lat in (-0.9, 0.9) for h in (0.25, 1.35)])
    milieu, T = axe((p0 + p1) / 2, 0.0, 0.8); suite = np.array([axe(pk, 0.0, HAUTEUR_CIBLE)[0] for pk in np.arange(2.0, 60.0, 2.0)])
    b = np.vstack([coins[:, :2], suite[:, :2]]); grille = Grille(cyl, *(b.min(0) - 40), *(b.max(0) + 40)); L = []
    for pk in np.arange(*DEPART["pk"], 1.0):
        for cote in ("gauche", "droite"):
            x, y, zb, _ = route.point(float(pk), cote, DEPART["decalage_m"]); z = terrain.z(np.array([x]), np.array([y]))[0]; z = (z if np.isfinite(z) else zb) + DEPART["hauteur_m"]
            if not hors_route(np.array([x]), np.array([y]))[0] or not libre(np.array([x]), np.array([y]), np.array([z]))[0]:
                continue
            p = np.array([x, y, z]); v = milieu - p; dist = float(np.linalg.norm(v)); angle = math.degrees(math.acos(np.clip(abs(v[:2] @ T) / max(np.linalg.norm(v[:2]), 1e-6), 0, 1)))
            devant = -(v[:2] @ T) > 0                               # la caméra est devant la voiture : on voit l'avant et le pilote
            L.append((int(visibles(p, coins, grille, terrain).sum()), int(visibles(p, suite, grille, terrain).sum()), devant, -abs(angle - 40.0), p, float(pk), cote, dist))
    if not L:
        return None
    nc = max(q[0] for q in L); q = max((q for q in L if q[0] == nc), key=lambda q: (q[2], q[1] >= 0.8 * max(u[1] for u in L), q[3])); f0 = float(np.clip(DEPART["part_image"] * CAPTEUR_MM * q[7] / LONGUEUR_VOITURE, FOCALE_MIN, FOCALE_MAX))
    s1 = max(deb, DEPART["zoom_des_le_pk"]); loin = rampes_de_zoom(q[4], 0.0, fin, max(n_rampes - 1, 1), route, s0); loin[0][2] = round(f0, 1)
    return q[4], q[5], q[6], (nc, len(coins)), ([[round(s1 + s0, 2), round(s0, 2), round(f0, 1), round(f0, 1)]] + loin)[:max(n_rampes, 1)]


# --- main ----------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rapport", type=Path, default=RAPPORT)
    a = ap.parse_args()
    t0 = time.time()

    ch = M08.chaussee()
    ref = M08.repere(ch)
    # vérification du repère : PK 0 de l'axe = ligne de départ de stage.json
    p0 = M09.vers_ir(np.array([ch["A"][int(np.argmin(np.abs(ch["pk"])))]]), ref)[0]
    depart = json.loads(STAGE.read_text(encoding="utf-8"))["timing"][0]["position"]
    ecart = float(np.abs(p0 - np.array(depart)).max())
    print(f"repère : PK 0 -> {np.round(p0, 3).tolist()} ; départ de stage.json {depart} ; écart {ecart:.3f} m")
    if ecart > 0.05:
        raise SystemExit("le repère ne correspond pas à la ligne de départ de stage.json")

    route = Route()
    largeur = np.hypot(*(route.G[:, :2] - route.D[:, :2]).T)
    arbre_axe = cKDTree(route.A[:, :2])
    terrain = Terrain()
    cyl, n_plantes, rep = lire_vegetation(arbre_axe)
    if any(abs(u - v) > 1e-3 for u, v in zip(rep, (ref["x0"], ref["y0"], ref["z0"]))):
        raise SystemExit(f"repère du manifeste {rep} différent de modele/repere.json")
    arbre_cyl = cKDTree(cyl[:, :2])
    r_cyl_max = float(cyl[:, 2].max())
    print(f"végétation : {n_plantes} plantes à moins de {RAYON_VEGETATION:.0f} m de la route, {len(cyl)} cylindres "
          f"({time.time() - t0:.0f} s)")

    if a.rapport.exists():
        rc = json.loads(a.rapport.read_text(encoding="utf-8"))["cell"]["replay_cameras"]
        s0 = float(rc["start_line_s_m"])
        cams = sorted(rc["items"], key=lambda c: c["trigger_s_m"])
    else:                                                       # NDO : pas encore de construction : caméras de l'hôte à l'échelle de la spéciale
        arr = float(json.loads(STAGE.with_name("..").resolve().joinpath(f"controle_{STAGE.parent.name}.json").read_text(encoding="utf-8"))["longueur_competitive"]["pk_arrivee_plan_m"])
        s0 = -float(route.pk[0])
        cams = [{"name": c["nom"], "s_m": float(np.clip(c["place"] * arr, route.pk[0] + 1, route.pk[-1] - 1)) + s0, "lateral_m": c["ecart_axe_m"], "above_m": c["hauteur_m"],
                 "trigger_s_m": float(np.clip(c["declencheur"] * arr, route.pk[0], route.pk[-1] - 1)) + s0, "ramps": c["rampes_de_zoom"]} for c in json.loads(HOTE.read_text(encoding="utf-8"))["cameras"]]
        print(f"pas de rapport de construction : {len(cams)} caméras du niveau hôte reportées sur {arr:.0f} m ; à relancer sur le PC après la première construction")
    PK_FIN = float(route.pk[-1])

    def hors_route(x, y):
        dd, k = arbre_axe.query(np.column_stack([x, y]))
        return dd > largeur[k] / 2 + DEGAGEMENT_ROUTE

    def libre(x, y, z):
        """Pas dans un cylindre de plante (dégagement compris)."""
        ok = np.ones(len(x), bool)
        for i, voisins in enumerate(arbre_cyl.query_ball_point(np.column_stack([x, y]), r_cyl_max + DEGAGEMENT)):
            if voisins:
                c = cyl[voisins]
                dedans = ((np.hypot(c[:, 0] - x[i], c[:, 1] - y[i]) < c[:, 2] + DEGAGEMENT)
                          & (z[i] > c[:, 3] - DEGAGEMENT) & (z[i] < c[:, 4] + DEGAGEMENT))
                ok[i] = not dedans.any()
        return ok

    resultats, avant_v, avant_c, apres_v, apres_c, sect_tot = {}, 0, 0, 0, 0, 0
    print(f"\n{'caméra':<11} {'portion (PK)':>15} {'PK':>6} {'côté':<7} {'déc.':>4} {'haut.':>5} "
          f"{'avant':>9} {'après':>9} {'portion vue':>11}")
    for i, cam in enumerate(cams):
        deb = cam["trigger_s_m"] - s0
        fin = cams[i + 1]["trigger_s_m"] - s0 if i + 1 < len(cams) else PK_FIN
        deb = max(deb, float(route.pk[0]))
        pk_c = np.arange(deb, fin + 1e-6, PAS_CIBLES)
        A = np.column_stack([np.interp(pk_c, route.pk, route.A[:, k]) for k in range(3)])
        cibles = A + np.array([0, 0, HAUTEUR_CIBLE])
        # place actuelle : depuis l'axe, + = à droite du sens de la course
        pk_act = cam["s_m"] - s0
        ax = np.array([np.interp(pk_act, route.pk, route.A[:, k]) for k in range(3)])
        tg = np.array([np.interp(pk_act, route.pk, route.T[:, k]) for k in range(2)])
        tg /= np.linalg.norm(tg)
        xy_act = ax[:2] + cam["lateral_m"] * np.array([tg[1], -tg[0]])
        z_sol = terrain.z(xy_act[0:1], xy_act[1:2])[0]
        act = np.array([*xy_act, (z_sol if np.isfinite(z_sol) else ax[2]) + cam["above_m"]])

        b = np.vstack([cibles[:, :2], act[None, :2]])
        grille = Grille(cyl, *(b.min(0) - PORTEE - 15), *(b.max(0) + PORTEE + 15))

        def note(p):
            proche = np.hypot(*(cibles[:, :2] - p[:2]).T) <= PORTEE
            if not proche.any():
                return 0, 0
            return int(visibles(p, cibles[proche], grille, terrain).sum()), int(proche.sum())

        v_av, c_av = note(act)
        # candidats
        def chercher(decalages):
            pks = np.unique(np.append(np.arange(deb, fin + 1e-6, PAS_PK), np.clip(pk_act, deb, fin)))
            cand = []
            for pk in pks:
                for cote in ("gauche", "droite"):
                    for dec in decalages:
                        x, y, z_bord, _ = route.point(pk, cote, dec)
                        cand.append((pk, cote, dec, x, y, z_bord))
            zb = np.array([c[5] for c in cand])
            cx, cy = np.array([c[3] for c in cand]), np.array([c[4] for c in cand])
            zs = terrain.z(cx, cy)
            zs = np.where(np.isfinite(zs), zs, [c[5] for c in cand])
            garde = hors_route(cx, cy)
            meilleurs = []
            for j in np.flatnonzero(garde):
                pk, cote, dec, x, y, _ = cand[j]
                zz = zs[j] + HAUTEURS
                zz = zz[zz - zb[j] <= HAUTEUR_ROUTE_MAX]
                if not len(zz):
                    continue
                ok = libre(np.full(len(zz), x), np.full(len(zz), y), zz)
                for h, z, o in zip(zz - zs[j], zz, ok):
                    if not o:
                        continue
                    v, c = note(np.array([x, y, z]))
                    meilleurs.append({"pk": float(pk), "cote": cote, "dec": float(dec), "h": float(h),
                                      "p": np.array([x, y, z]), "v": v, "c": c,
                                      "dist": float(math.hypot(x - act[0], y - act[1]))})
            return meilleurs

        meilleurs = chercher(DECALAGES)
        if max((m["v"] for m in meilleurs), default=0) < PART_FAIBLE * len(pk_c):      # NDO : sous-bois serré, on accepte une caméra plus près de la route
            v0 = max((m["v"] for m in meilleurs), default=0)
            meilleurs += [m for m in chercher(DECALAGES_SERRES) if m["v"] >= v0 + 3]
        nom = cam["name"]
        if not meilleurs:
            print(f"{nom:<11} aucun candidat libre ; place actuelle gardée")
            continue
        v_max = max(m["v"] for m in meilleurs)
        seuil = v_max - max(1, TOLERANCE * v_max)
        milieu = (deb + fin) / 2
        egaux = [m for m in meilleurs if m["v"] >= seuil]
        m = min(egaux, key=lambda m: (m["pk"] > milieu, -m["v"], m["h"], m["dec"], m["dist"]))
        sect_tot += len(pk_c)
        avant_v, avant_c, apres_v, apres_c = avant_v + v_av, avant_c + c_av, apres_v + m["v"], apres_c + m["c"]
        pos = M09.vers_ir(m["p"][None, :], ref)[0]
        resultats[nom] = {
            "position": [round(float(u), 3) for u in pos],
            "zoom": rampes_de_zoom(m["p"], deb, fin, int(cam.get("ramps", 2)), route, s0), "pk_m": round(m["pk"], 1), "cote": m["cote"],
            "decalage_m": round(m["dec"], 1), "hauteur_m": round(m["h"], 1), "visibles": m["v"], "cibles": m["c"],
            "portion_pk_m": [round(deb, 1), round(fin, 1)], "points_portion": int(len(pk_c)),
            "avant": {"pk_m": round(pk_act, 1), "lateral_m": cam["lateral_m"], "hauteur_m": cam["above_m"],
                      "visibles": v_av, "cibles": c_av},
            "deplacement_m": round(m["dist"], 1)}
        if deb <= 0 < fin:                                     # NDO : la caméra de la ligne de départ suit sa propre règle
            dep = camera_de_depart(route, terrain, cyl, libre, hors_route, deb, fin, int(cam.get("ramps", 2)), s0)
            if dep:
                resultats[nom].update(position=[round(float(u), 3) for u in M09.vers_ir(dep[0][None, :], ref)[0]], pk_m=dep[1], cote=dep[2], decalage_m=DEPART["decalage_m"], hauteur_m=DEPART["hauteur_m"], zoom=dep[4],
                                      depart={"coins_de_la_voiture_vus": dep[3][0], "sur": dep[3][1]})
                print(f"caméra de départ ({nom}) : PK {dep[1]:.0f} {dep[2]}, {DEPART['hauteur_m']} m de haut, {DEPART['decalage_m']} m du bord ; {dep[3][0]} coins de la voiture vus sur {dep[3][1]} ; zoom {dep[4]}")
        print(f"{nom:<11} {deb:7.0f}-{fin:<7.0f} {m['pk']:6.0f} {m['cote']:<7} {m['dec']:4.1f} {m['h']:5.1f} "
              f"{v_av:4d}/{c_av:<4d} {m['v']:4d}/{m['c']:<4d} {m['v'] / len(pk_c):10.0%}")

    print(f"\nensemble : avant {avant_v}/{avant_c} cibles vues ({avant_v / max(avant_c, 1):.0%}), "
          f"après {apres_v}/{apres_c} ({apres_v / max(apres_c, 1):.0%}) ; "
          f"{apres_v}/{sect_tot} points de toutes les portions ({apres_v / max(sect_tot, 1):.0%})")
    SORTIE.write_text(json.dumps({
        "note": ("Places des caméras de replay (scripts/26_cameras_replay.py, 11/12/2026) : choisies pour voir leur "
                 "portion de route sans végétation ni terrain dans la ligne de vue. position = repère de l'IR "
                 "(m ; X = x_L93 - x0, Y = altitude NGF, Z = -(y_L93 - y0)) ; pk_m, cote, decalage_m (au-delà du "
                 "bord de chaussée), hauteur_m (au-dessus du sol) ; visibles / cibles = points de l'axe (tous les 5 m, "
                 "à 1 m au-dessus de la chaussée) de la portion vus / à moins de 120 m de la caméra. zoom = rampes "
                 "[s début, s fin (m, abscisse acr-ref = PK + ligne de départ), focale début, focale fin (mm)], "
                 "focale proportionnelle à la distance caméra-voiture (voiture au quart de l'image, 18 à 120 mm)."),
        "cameras": resultats}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"écrit : {SORTIE.relative_to(RACINE)} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
