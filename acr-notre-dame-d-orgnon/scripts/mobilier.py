"""Objets de bord de route posés avec des maillages du jeu (data/reference/mobilier_bord_de_route.json) : poteaux
électriques et leurs câbles, panneaux du rallye et panneaux routiers, barrières, rochers, piquets de rubalise ; et
tracés des objets en long fabriqués par le paquet (rubalises, lisses en bois, barrières de piste).

Module commun à 09_export_stage_ir.py (collisions) et 16_paquet_unreal.py (décor), pour que les deux lisent la même
liste et placent chaque objet au même endroit.

Chaque objet rendu par `objets()` est un dictionnaire : type, maillage_jeu, x, y (Lambert-93), z_sol (altitude NGF du
terrain, ou du bord de chaussée si le terrain n'est pas connu), pk, cote, dir (vecteur unitaire est / nord du sens de
la course en ce point), lacet_relatif_deg, collision (ou None), source.
"""
import csv
import json
import math
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
FICHIER = RACINE / "data" / "reference" / "mobilier_bord_de_route.json"
CREUX_MAX_M = 1.5
PORTEE_MIN_M = 30.0


class Route:
    def __init__(self):
        with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
            r = list(csv.DictReader(f))
        c = lambda *k: np.array([[float(x[a]) for a in k] for x in r])          # noqa: E731
        self.pk = c("pk_m")[:, 0]
        self.A, self.G, self.D = c("x_axe", "y_axe", "z_axe"), c("x_gauche", "y_gauche", "z_gauche"), c("x_droite", "y_droite", "z_droite")
        t = np.gradient(self.A[:, :2], axis=0)
        self.T = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        self._mnt = None

    def _interp(self, tab, pk):
        return np.array([np.interp(pk, self.pk, tab[:, k]) for k in range(tab.shape[1])])

    def point(self, pk, cote, decalage):
        """(x, y, z du bord, vecteur du sens de la course) à `decalage` mètres au-delà du bord de chaussée."""
        a, e, t = self._interp(self.A, pk), self._interp(self.G if cote == "gauche" else self.D, pk), self._interp(self.T, pk)
        n = e[:2] - a[:2]
        n /= max(np.linalg.norm(n), 1e-9)
        p = e[:2] + n * decalage
        return float(p[0]), float(p[1]), float(e[2]), t / max(np.linalg.norm(t), 1e-9)

    def z_terrain(self, x, y, defaut):
        """Altitude du terrain (data/processed/mnt_couloir_1m.tif), ou `defaut` hors du modèle."""
        if self._mnt is None:
            f = RACINE / "data" / "processed" / "mnt_couloir_1m.tif"
            if f.exists():
                import rasterio
                with rasterio.open(f) as d:
                    self._mnt = (d.read(1).astype(np.float64), d.transform, d.nodata)
            else:
                self._mnt = False
        if not self._mnt:
            return defaut
        z, tr, nd = self._mnt
        c, l = (x - tr.c) / tr.a - 0.5, (y - tr.f) / tr.e - 0.5
        c0, l0 = int(np.floor(c)), int(np.floor(l))
        if c0 < 0 or l0 < 0 or c0 + 1 >= z.shape[1] or l0 + 1 >= z.shape[0]:
            return defaut
        v = z[l0:l0 + 2, c0:c0 + 2]
        if not np.isfinite(v).all() or (nd is not None and (v == nd).any()):
            return defaut
        fc, fl = c - c0, l - l0
        z = float(v[0, 0] * (1 - fc) * (1 - fl) + v[0, 1] * fc * (1 - fl) + v[1, 0] * (1 - fc) * fl + v[1, 1] * fc * fl)
        # parking aplani, comme le terrain de 08_modele_3d.py (scripts/aplanissements.py)
        import aplanissements
        return float(aplanissements.aplanir(x, y, z))

    def assiette(self, x, y, defaut, d, lacet_relatif, longueur=3.6, largeur=1.6, maxi=14.0):
        """(tangage, roulis) Unreal, en degrés, d'un objet large posé sur le sol : plan moyen du terrain sous ses appuis.
        d : sens de la course ; tangage > 0 = avant relevé, roulis > 0 = côté droit baissé. Bornés à maxi degrés."""
        a = math.atan2(-d[1], d[0]) + math.radians(lacet_relatif); av, dr = (math.cos(a), -math.sin(a)), (-math.sin(a), -math.cos(a)); L = []
        for u in (-0.5, 0.0, 0.5):
            for v in (-0.5, 0.0, 0.5):
                p, q = u * longueur, v * largeur; L.append((p, q, 1.0, self.z_terrain(x + p * av[0] + q * dr[0], y + p * av[1] + q * dr[1], defaut)))
        L = np.array(L); s = np.linalg.lstsq(L[:, :3], L[:, 3], rcond=None)[0]; t = math.atan(s[0]); r = -math.atan(s[1] * math.cos(t)); b = lambda v: max(-maxi, min(maxi, math.degrees(v)))  # noqa: E731
        return round(b(t), 1), round(b(r), 1)


def charger():
    return json.loads(FICHIER.read_text(encoding="utf-8")) if FICHIER.exists() else None


def alea(pk, k):
    """Nombre entre 0 et 1, varié mais reproductible (le décor et la physique doivent tirer les mêmes)."""
    return (math.sin(pk * 12.9898 + k * 78.233) * 43758.5453) % 1.0


def _points_en_long(route, e):
    """Points (pk, côté, décalage) d'un objet en long, espacés de `pas_m` au plus. L'objet est donné soit par
    pk_debut_m, pk_fin_m, cote, decalage_m (et decalage_fin_m), soit par une liste « points » de [pk, côté, décalage]
    quand il change de côté ou de décalage en chemin."""
    pts = e.get("points") or [[e["pk_debut_m"], e["cote"], e["decalage_m"]],
                              [e["pk_fin_m"], e["cote"], e.get("decalage_fin_m", e["decalage_m"])]]
    pas, out = float(e.get("pas_m", 5.0)), []
    for (p0, c0, d0), (p1, c1, d1) in zip(pts[:-1], pts[1:]):
        if c0 != c1:                                   # d'un côté à l'autre : un seul tronçon, sans point entre deux
            n = 1
        else:
            x0, y0, _, _ = route.point(p0, c0, d0)
            x1, y1, _, _ = route.point(p1, c1, d1)
            n = max(1, int(math.ceil(max(abs(p1 - p0), math.hypot(x1 - x0, y1 - y0)) / pas)))
        for k in range(n):
            out.append((p0 + (p1 - p0) * k / n, c0, d0 + (d1 - d0) * k / n))
    out.append(tuple(pts[-1]))
    return out


def en_long(route=None):
    """Objets en long fabriqués par le paquet : pour chacun, son genre (rubalise, lisse_bois, barriere_de_piste), ses
    réglages et ses points {x, y, z_sol, pk, cote} le long de son tracé."""
    cfg = charger()
    if cfg is None:
        return []
    route = route or Route()
    out = []
    for genre in ("rubalises", "lisses"):
        for e in cfg.get(genre, []):
            pts = []
            for pk, cote, dec in _points_en_long(route, e):
                x, y, zb, _ = route.point(pk, cote, dec)
                pts.append({"x": x, "y": y, "z_sol": max(route.z_terrain(x, y, zb), zb - 1.0), "pk": float(pk), "cote": cote})
            out.append({"genre": e.get("genre", "rubalise" if genre == "rubalises" else "lisse_bois"), "points": pts,
                        **{k: v for k, v in e.items() if k not in ("points",)}})
            if genre == "rubalises" and e.get("appui", "piquets") != "piquets":
                # rubalise nouée à des troncs ou à des piquets de bois : nos arbres ne sont pas à la place des vrais,
                # donc un piquet de bois mince à chaque appui, pour que le ruban ne flotte pas en l'air
                out.append({"genre": "lisse_bois", "points": pts, "hauteur_m": float(e.get("hauteur_m", 0.9)) + 0.06,
                            "section_poteau_m": 0.06, "sans_lisse": True, "source": e.get("source", "")})
    return out


def coucher_les_rochers(out, route):
    """Rochers posés sur une pente : penchés comme elle (24 degrés au plus dans chaque sens) et un peu enfoncés, pour qu'on n'en voie jamais le dessous (NDO, 29/12/2026 ; vu au PK 2905 à gauche)."""
    for o in out:
        if not o["type"].startswith(("rocher_", "gris_")) or o["echelle"] < 0.3 or "tangage_deg" in o:
            continue
        e = o["echelle"]; r = 0.42 * e; o["tangage_deg"], o["roulis_deg"] = route.assiette(o["x"], o["y"], o["z_sol"], o["dir"], o["lacet_relatif_deg"], max(2 * r, 1.0), max(2 * r, 1.0), 24.0); a = math.atan2(-o["dir"][1], o["dir"][0]) + math.radians(o["lacet_relatif_deg"])
        zc = route.z_terrain(o["x"], o["y"], o["z_sol"]); g, h = math.tan(math.radians(o["tangage_deg"])), math.tan(math.radians(o["roulis_deg"])); creux = 0.0
        for k in range(8):
            u, v = r * math.cos(k * math.pi / 4), r * math.sin(k * math.pi / 4); x, y = o["x"] + u * math.cos(a) - v * math.sin(a), o["y"] - u * math.sin(a) - v * math.cos(a); creux = max(creux, zc + u * g - v * h - route.z_terrain(x, y, o["z_sol"]))
        o["enfoncement_m"] = round(o["enfoncement_m"] + min(max(creux - 0.02, 0.0), 0.25 * e), 3)


def teinter(out, types):
    """Blocs gris et moussus du sous-bois : ceux que data/reference/blocs_teinte.json dit gris prennent le modèle gris (NDO, 29/12/2026)."""
    f = FICHIER.parent / "blocs_teinte.json"; B = [o for o in out if o["type"].startswith("rocher_") and "gris_" + o["type"][-1] in types]
    if not f.exists() or not B:
        return
    from scipy.spatial import cKDTree
    T = json.loads(f.read_text(encoding="utf-8")); arbre = cKDTree([[float(v) for v in k.split("_")] for k in T]); V = [t[3] for t in T.values()]
    p = FICHIER.parent / "releve_permanent.json"; clairs = set(json.loads(p.read_text(encoding="utf-8")).get("rochers_clairs", [])) if p.exists() else set()          # NDO : relus à l'œil, clairs malgré l'ombre de la photo
    for o, d, k in zip(B, *arbre.query([[o["x"], o["y"]] for o in B])):
        if d < 0.4 and V[k] == "gris" and str(o.get("source", "")).split(" ")[0] not in clairs:
            o["type"] = "gris_" + o["type"][-1]; o["maillage_jeu"] = types[o["type"]]["maillage_jeu"]
        elif d < 0.4 and V[k] == "blanc" and "rocher_blanc_" + o["type"][-1] in types:                    # NDO (30/12/2026) : calcaire blanc, un tiers plus clair
            o["type"] = "rocher_blanc_" + o["type"][-1]; o["maillage_jeu"] = types[o["type"]]["maillage_jeu"]


def objets(route=None):
    """Liste de tous les objets à poser, et, par ligne électrique, la liste ordonnée de ses poteaux."""
    cfg = charger()
    if cfg is None:
        return [], []
    route = route or Route()
    types = cfg["types"]
    out, lignes = [], []

    def ajoute(typ, pk, cote, dec, source, echelle=1.0, lacet_en_plus=0.0):
        t = types[typ]
        x, y, zb, d = route.point(pk, cote, dec)
        lacet = float(t.get("lacet_relatif_deg", 0)) + lacet_en_plus
        if t.get("lacet_aleatoire"):
            lacet += (pk * 137.5) % 360.0                         # orientation variée, mais reproductible
        # un objet relevé au bord de la route n'est jamais à plus d'un mètre sous la chaussée (remblai mal rendu)
        o = {"type": typ, "maillage_jeu": t["maillage_jeu"], "x": x, "y": y, "z_sol": max(route.z_terrain(x, y, zb), zb - 1.0), "z_bord": zb,
             "pk": float(pk), "cote": cote, "dir": [float(d[0]), float(d[1])], "lacet_relatif_deg": lacet,
             "echelle": float(t.get("echelle", 1.0)) * echelle, "enfoncement_m": float(t.get("enfoncement_m", 0.03)),
             "collision": t.get("collision"), "cable": t.get("cable"), "source": source}
        if t.get("suit_le_sol"):                                  # véhicule garé : penché comme le sol, pas suspendu en l'air
            o["tangage_deg"], o["roulis_deg"] = route.assiette(x, y, zb, d, lacet)
        out.append(o)
        return o

    def pk_hors_ravin(pk, cote, dec):
        """Un poteau ne se plante pas dans un ravin : si le terrain est à plus de CREUX_MAX_M sous la chaussée (pont,
        ponceau), il est décalé le long de la ligne, de 8 m en 8 m, jusqu'à 24 m."""
        for d in (0, 8, -8, 16, -16, 24, -24):
            x, y, zb, _ = route.point(pk + d, cote, dec)
            if route.z_terrain(x, y, zb) - zb > -CREUX_MAX_M:
                return pk + d
        return pk

    for l in cfg.get("lignes_electriques", []):
        poteaux, dernier = [], -1e9
        for p in l["poteaux"]:
            dec = p.get("decalage_m", l.get("decalage_m", 2.5))
            typ, cote = p.get("type", "poteau_beton"), p.get("cote", l["cote"])      # une ligne peut changer de côté
            if l.get("releve"):                                  # poteau relevé sur la vidéo : posé où il a été vu
                pk = p["pk_m"]
            else:
                pk = pk_hors_ravin(p["pk_m"], cote, dec)
                if pk - dernier < PORTEE_MIN_M:                  # deux poteaux décalés l'un vers l'autre : un seul
                    continue
            poteaux.append(ajoute(typ, pk, cote, dec, p.get("statut") or l.get("source", "")))
            dernier = pk
        lignes.append({"nom": l["nom"], "cables": bool(l.get("cables")), "poteaux": poteaux})
    for o in cfg.get("objets", []):
        a = ajoute(o["type"], o["pk_m"], o["cote"], o["decalage_m"], o.get("source", ""), echelle=float(o.get("echelle", 1.0)), lacet_en_plus=float(o.get("lacet_en_plus_deg", 0)))
        if "collision" in o:                                     # collision propre à l'objet (rochers relevés un par un)
            a["collision"] = o["collision"]
        if "enfoncement_m" in o:                                 # objet large sur un sol en pente : réglé à la main
            a["enfoncement_m"] = float(o["enfoncement_m"])
    # Rochers : un tronçon de bord de route donne une rangée de blocs du jeu, de taille et d'orientation variées.
    # Hauteur visée tirée entre les deux bornes relevées ; le bloc ne mord jamais sur la chaussée ; au-dessus de
    # 35 cm il a une collision (cylindre de roche, plus étroit que le bloc pour ne pas arrêter une roue qui le frôle).
    blocs = [k for k in types if k.startswith("rocher_") and not k.startswith("rocher_blanc_")]
    for r in cfg.get("rochers", []):
        h0, h1 = r["hauteur_m"]
        L = float(r.get("pk_fin_m", r["pk_debut_m"]) - r["pk_debut_m"])
        n = max(1, int(round(L / r.get("pas_m", 2.4)))) if L > 0 else int(r.get("nombre", 1))
        for k in range(n):
            pk = r["pk_debut_m"] + ((k + 0.5) * L / n if L > 0 else 0.9 * k)
            # vu en jeu le 13/11/2026 : « rochers ronds identiques alignés ». L'espacement, la taille et l'enfoncement
            # varient donc d'un bloc à l'autre, et un bloc sur quatre est petit, calé contre son voisin.
            if L > 0:
                pk += (alea(pk, 7) - 0.5) * 0.8 * L / n
            h = h0 + (h1 - h0) * alea(pk, 1) ** 1.6
            if alea(pk, 8) < 0.25:
                h *= 0.45
            # un bloc du jeu n'est pas grossi ni réduit de plus du double : choix parmi ceux dont la taille convient
            # (les blocs du projet, scripts/pierres_calcaires.py, portent leurs propres bornes : « echelle_libre »)
            ok = [k for k in blocs if types[k].get("echelle_libre", (0.55, 1.9))[0] <= h / types[k]["hauteur_native_m"]
                  <= types[k].get("echelle_libre", (0.55, 1.9))[1]] or \
                [min(blocs, key=lambda k: abs(math.log(h / types[k]["hauteur_native_m"])))]
            typ = ok[int(alea(pk, 2) * len(ok)) % len(ok)]
            t = types[typ]
            ech = h / t["hauteur_native_m"]
            demi = 0.5 * t["largeur_native_m"] * ech
            dec = max(r["decalage_m"] + (alea(pk, 3) - 0.3) * r.get("profondeur_m", 0.8), demi + 0.15)
            o = ajoute(typ, pk, r["cote"], dec, r.get("source", ""), echelle=ech)
            o["enfoncement_m"] = (0.12 + 0.28 * alea(pk, 9)) * h          # un rocher sort du sol, il n'est pas posé dessus
            o["collision"] = ({"forme": "cylinder", "paroi": "PM_WallRock", "diametre_m": round(1.5 * demi, 2),
                               "hauteur_m": round(h + 0.3, 2), "enfoui_m": 0.3} if h >= 0.35 else None)
    # Piquets des rubalises : un piquet du jeu à chaque point d'appui (sauf rubalise tendue entre des arbres).
    for e in cfg.get("rubalises", []):
        if e.get("appui", "piquets") != "piquets":
            continue
        for pk, cote, dec in _points_en_long(route, e):
            ajoute("piquet_rubalise", pk, cote, dec, e.get("source", ""))
    for r in cfg.get("rangees", []):
        n = max(1, int(round((r["pk_fin_m"] - r["pk_debut_m"]) / r["pas_m"])))
        for k in range(n):
            ajoute(r["type"], r["pk_debut_m"] + (k + 0.5) * (r["pk_fin_m"] - r["pk_debut_m"]) / n, r["cote"], r["decalage_m"], r.get("source", ""))
    teinter(out, types)
    coucher_les_rochers(out, route)
    return out, lignes


# Commissaires et spectateurs du jeu déplacés sur la spéciale (docs/15_commissaires_et_public.md, méthode A) : les
# 10 personnages animés du niveau persistant de Hafren South (parc d'assistance). L'étape 1 (acr-ref stage-build
# --characters 1, retouche pc/patches/0005-personnages.patch) réécrit leur position et leur lacet ; rien d'autre.
PERSONNAGES_DU_JEU = {
    "BC_Marshal110": ("BC_Marshal_C", "commissaire photographe en chasuble orange, qui parle"),
    "BC_Marshal111": ("BC_Marshal_C", "commissaire en gilet jaune, radio"),
    "BC_Marshal112": ("BC_Marshal_C", "commissaire en gilet jaune, tablette"),
    "BC_Marshal113": ("BC_Marshal_C", "commissaire en gilet orange, debout"),
    "BC_HighResCrowd": ("BC_HighResCrowd_C", "spectateur (homme, tenue de printemps)"),
    "BC_HighResCrowd2": ("BC_HighResCrowd_C", "spectateur avec un appareil photo"),
    "BC_HighResCrowd3": ("BC_HighResCrowd_C", "spectatrice (tenue de printemps)"),
    "BC_HighResCrowd4": ("BC_HighResCrowd_C", "spectateur (homme, tenue de printemps)"),
    "BC_HighResCrowd5": ("BC_HighResCrowd_C", "spectatrice (tenue de printemps)"),
    "BC_HighResCrowd6": ("BC_HighResCrowd_C", "spectateur (homme, tenue de printemps)"),
}
DEGAGEMENT_MIN_M = 1.0      # un personnage n'est jamais à moins d'un mètre du bord d'une chaussée de la spéciale
REGARD_AMONT_M = 15.0       # par défaut, il regarde l'axe 15 m en amont : la voiture qui arrive


def personnages(route=None):
    """Personnages du jeu posés aux places de `commissaires_et_public_non_poses` (champ « personnages » de chaque
    entrée : étiquettes d'acteurs du jeu). Les personnes d'une même entrée sont écartées de 0,8 à 1,2 m le long de la
    route autour de pk_m + glissement_m ; decalages_m donne au besoin un décalage par personne. Chacune regarde l'axe
    de la chaussée regard_amont_m en amont (la voiture qui arrive, ou la ligne de départ).

    Rend une liste de dictionnaires : actor, classe, description, role, pk, cote, decalage_m, x, y (Lambert-93), z_sol
    (altitude NGF du terrain, jamais plus d'un mètre sous le bord), z_bord, regard (vecteur unitaire est / nord),
    cap_deg (azimut du regard depuis le nord, sens horaire), degagement_m (distance au bord de chaussée le plus
    proche, toute la spéciale comprise), exterieur_virage (rayon en m si la personne est à l'extérieur d'un virage
    de 40 à 300 m de rayon, sinon None), source."""
    cfg = charger()
    if cfg is None:
        return []
    route = route or Route()
    demi = np.maximum(np.linalg.norm(route.G[:, :2] - route.A[:, :2], axis=1), np.linalg.norm(route.D[:, :2] - route.A[:, :2], axis=1))
    out, vus = [], set()
    for e in (cfg.get("commissaires_et_public_non_poses") or {}).get("liste", []):
        noms = e.get("personnages") or []
        if not noms:
            continue
        decs = e.get("decalages_m") or [e["decalage_m"]] * len(noms)
        if len(decs) != len(noms):
            raise SystemExit(f"commissaires_et_public_non_poses, PK {e['pk_m']} : decalages_m et personnages de longueurs différentes")
        le_long = [0.0]
        for k in range(1, len(noms)):
            le_long.append(le_long[-1] + 0.8 + 0.4 * alea(e["pk_m"], k))
        milieu = 0.5 * (le_long[0] + le_long[-1])
        for k, nom in enumerate(noms):
            if nom not in PERSONNAGES_DU_JEU:
                raise SystemExit(f"personnage inconnu : {nom} (connus : {', '.join(PERSONNAGES_DU_JEU)})")
            if nom in vus:
                raise SystemExit(f"personnage posé deux fois : {nom}")
            vus.add(nom)
            pk = float(e["pk_m"] + e.get("glissement_m", 0.0) + le_long[k] - milieu)
            x, y, zb, t = route.point(pk, e["cote"], decs[k])
            cible = route._interp(route.A, pk - float(e.get("regard_amont_m", REGARD_AMONT_M)))
            r = np.array([cible[0] - x, cible[1] - y])
            r /= max(np.linalg.norm(r), 1e-9)
            # dégagement : distance à l'axe moins la demi-largeur, au point de la spéciale le plus défavorable
            degag = float(np.min(np.hypot(route.A[:, 0] - x, route.A[:, 1] - y) - demi))
            # virage : variation de cap sur ±25 m ; à gauche (> 0), l'extérieur est à droite
            t0, t1 = route._interp(route.T, pk - 25.0), route._interp(route.T, pk + 25.0)
            dcap = math.atan2(t0[0] * t1[1] - t0[1] * t1[0], t0[0] * t1[0] + t0[1] * t1[1])
            rayon = 50.0 / max(abs(dcap), 1e-9)
            dehors = (dcap > 0) == (e["cote"] == "droite")
            out.append({"actor": nom, "classe": PERSONNAGES_DU_JEU[nom][0], "description": PERSONNAGES_DU_JEU[nom][1],
                        "role": e.get("role", ""), "pk": pk, "cote": e["cote"], "decalage_m": float(decs[k]),
                        # une personne se tient sur le sol réel (pas de plancher sous le bord comme pour les poteaux :
                        # derrière un muret, le terrain peut être à 2 m sous la route) ; 09 prend le sol physique
                        "x": x, "y": y, "z_sol": route.z_terrain(x, y, zb), "z_bord": zb,
                        "regard": [float(r[0]), float(r[1])], "cap_deg": math.degrees(math.atan2(r[0], r[1])) % 360.0,
                        "degagement_m": degag, "exterieur_virage": round(rayon) if dehors and 40.0 <= rayon <= 300.0 else None,
                        "source": e.get("source", "")})
            if degag < DEGAGEMENT_MIN_M:
                raise SystemExit(f"{nom} (PK {pk:.1f}) à {degag:.2f} m d'une chaussée de la spéciale (minimum {DEGAGEMENT_MIN_M} m)")
            # jamais à l'extérieur d'un virage rapide, à moins de 5 m du bord (hors des 100 premiers mètres, où la
            # voiture sort de l'arrêt du départ et passe lentement)
            if out[-1]["exterieur_virage"] and pk > 100.0 and decs[k] < 5.0:
                raise SystemExit(f"{nom} (PK {pk:.1f}) à l'extérieur d'un virage de {out[-1]['exterieur_virage']} m de rayon, "
                                 f"à {decs[k]} m du bord : l'écarter (decalages_m) ou le déplacer")
    return out


if __name__ == "__main__":
    import collections
    o, l = objets()
    print(len(o), "objets :", dict(collections.Counter(x["type"] for x in o)))
    for x in l:
        p = x["poteaux"]
        print(f"ligne {x['nom']} : {len(p)} poteaux, portées de {min(np.hypot(p[i + 1]['x'] - p[i]['x'], p[i + 1]['y'] - p[i]['y']) for i in range(len(p) - 1)):.0f} à "
              f"{max(np.hypot(p[i + 1]['x'] - p[i]['x'], p[i + 1]['y'] - p[i]['y']) for i in range(len(p) - 1)):.0f} m ; "
              f"terrain par rapport au bord : {min(q['z_sol'] - q['z_bord'] for q in p):+.1f} à {max(q['z_sol'] - q['z_bord'] for q in p):+.1f} m")
