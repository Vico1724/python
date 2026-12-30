"""Habille les vraies plantes du bord de route avec les modèles du jeu (27/12/2026).

Demande du directeur : « Position, hauteur et essence réelles, garrigue continue, feuillage dense, plantes à l'échelle uniforme »,
et « pose-le un peu plus haut plutôt que de le rapetisser ». Le jeu n'a ni chêne vert ni chêne blanc, et ses arbres ont tous
un feuillage qui descend bas : posés tels quels, ils faisaient une haie dense là où la vraie route montre des troncs.

Pour chaque plante mesurée (data/reference/vegetation_reelle.csv.gz : hauteur, premières branches, rayon, essence, pied) :
  - le modèle, l'échelle (uniforme) et la hauteur de pose sont choisis ensemble pour que la cime, le rayon et les premières
    branches tombent aux vraies hauteurs ;
  - si le feuillage doit commencer plus haut que celui du modèle, l'arbre est posé plus haut, sur un tronc à nous
    (MODELES_DE_TRONC : fûts et cépées, écorce libre de droits) ;
  - sous DEGAGE_M au-dessus de la route, aucune branche ne passe le bord de l'enrobé ; plus haut, le vrai surplomb est permis ;
  - un arbre dont le pied et la cime ne sont pas à l'aplomb l'un de l'autre est penché d'autant (12° au plus).
Utilisé par 10b_vegetation_reelle.py ; les troncs sont fabriqués par 16_paquet_unreal.py (`troncs_du_projet`).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

import genets

ROOT = Path(__file__).resolve().parents[1]
RELEVES = ROOT / "pc" / "etape2_unreal" / "releves"
ARBRES, SOL = "Foliage/Trees/", "Foliage/GroundCover/"
DEGAGE_M = 4.3            # au-dessus de la route : rien ne dépasse le bord de l'enrobé plus bas
ENTRE_M = 0.05            # tolérance au bord de l'enrobé
SURPLOMB_M = 0.8          # au-dessus de DEGAGE_M : surplomb permis en plus de celui qui est mesuré
PENCHE_MAX = 12.0         # degrés, feuillage
TRONC_PENCHE_MAX = 25.0   # degrés, nos troncs : ils s'inclinent pour rejoindre un houppier décalé
# Pins de plus de six mètres dont le houppier est en l'air : les jeunes pins du jeu, touffus jusqu'au pied, y font une boule sur un mât. On leur préfère
# les pins adultes, aux branches visibles sous le feuillage (tour 1, PK -26 et -6). Malus ajouté au choix du modèle de tête.
PIN_ADULTE = {"SM_AleppoPine03": 0.45, "SM_AleppoPine04": 0.25, "SM_AleppoPine06": 0.30, "SM_AleppoPine07": 0.50, "SM_AleppoPine08": 0.50, "SM_AleppoPine10": 0.40, "SM_AleppoPine14": 0.25}
MOIGNON = 1.0             # poids, dans le choix d'un modèle, de 10 cm de tronc coupé visibles en l'air
# essence -> (nom français écrit dans la table, [(modèle, malus)]). Le malus ajoute au coût : modèle moins ressemblant, ou à garder rare.
MODELES = {
    "pin_alep": ("pin d'Alep", [("AleppoPine/SM_AleppoPine01", 0), ("AleppoPine/SM_AleppoPine02", 0), ("AleppoPine/SM_AleppoPine03", 0.12), ("AleppoPine/SM_AleppoPine04", 0.05), ("AleppoPine/SM_AleppoPine05", 0),
                                ("AleppoPine/SM_AleppoPine06", 0.10), ("AleppoPine/SM_AleppoPine07", 0), ("AleppoPine/SM_AleppoPine08", 0.10), ("AleppoPine/SM_AleppoPine09", 0), ("AleppoPine/SM_AleppoPine10", 0.05),
                                ("AleppoPine/SM_AleppoPine11", 0), ("AleppoPine/SM_AleppoPine14", 0.10), ("AleppoPine/SM_AleppoPine15", 0)]),
    "pin_sylvestre": ("autre pin (pignon ou maritime)", [("BlackpineMonteCarlo/SM_BlackpineMonteCarlo06", 0), ("BlackpineMonteCarlo/SM_BlackpineMonteCarlo09", 0), ("BlackpineMonteCarlo/SM_BlackpineMonteCarlo01", 0.1)]),
    "autre:cedre": ("cèdre", [("BlackpineMonteCarlo/SM_BlackpineMonteCarlo01", 0), ("BlackpineMonteCarlo/SM_BlackpineMonteCarlo02", 0), ("BlackpineMonteCarlo/SM_BlackpineMonteCarlo12", 0), ("BlackpineMonteCarlo/SM_BlackpineMonteCarlo03", 0)]),
    "chene_vert": ("chêne vert", [("Boxthorn/SM_Boxthorn01", 0), ("Boxthorn/SM_Boxthorn02", 0), ("Boxthorn/SM_Boxthorn03", 0.05), ("Boxthorn/SM_Boxthorn05", 0)]),
    "chene_blanc": ("chêne pubescent", [("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo01", 0), ("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo02", 0), ("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo03", 0.02), ("Blackmaple/SM_Blackmaple06", 0.05)]),
    "olivier": ("olivier", [("Olivetree/SM_Olivetree01", 0), ("Olivetree/SM_Olivetree02", 0), ("Olivetree/SM_Olivetree03", 0)]),
    "cypres": ("cyprès", [("Cypress/SM_Cypress01", 0), ("Cypress/SM_Cypress02", 0)]),
    "genevrier": ("genévrier", [("Cypress/SM_Cypress03", 0), ("Cypress/SM_Cypress04", 0)]),
    "figuier": ("figuier", [("Fig/SM_Fig01", 0), ("Fig/SM_Fig02", 0)]),
}
for _e, _n in (("erable", "érable"), ("frene", "frêne"), ("peuplier", "peuplier"), ("autre:amandier", "amandier"), ("autre:poirier", "poirier"), ("autre:pecher", "pêcher")):
    MODELES[_e] = (_n, MODELES["chene_blanc"][1])
BUISSONS = {
    "buisson_persistant": ("buisson de chêne vert, filaire ou buis", [("Boxthorn/SM_Boxthorn01", 0), ("Boxthorn/SM_Boxthorn02", 0), ("Boxthorn/SM_Boxthorn03", 0.05), ("Willow/SM_Willow_04a", 0.08)]),
    "buisson_sous_bois": ("lierre et petites plantes de sous-bois", [("Boxthorn/SM_Boxthorn04", 0), ("Boxthorn/SM_Boxthorn01", 0.15), ("Boxthorn/SM_Boxthorn02", 0.10), ("Willow/SM_Willow_03b", 0.35)]),
    "buisson_genevrier": ("genévrier", [("Cypress/SM_Cypress03", 0), ("Cypress/SM_Cypress04", 0)]),
    "buisson_genet": ("genêt", [(f"Genet/{genets.PREFIXE}{_g}", 0) for _g in genets.MODELES]),                    # gerbes de tiges du projet (genets.py, 30/12/2026) : le saule du jeu en faisait des boules
    "buisson_garrigue": ("garrigue (romarin, ciste, thym)", [("Willow/SM_Willow_01", 0), ("Willow/SM_Willow_03a", 0), ("Willow/SM_Willow_03b", 0), ("WillowFlower/SM_WillowFlower_02", 0.05)]),
    "buisson_ronces": ("ronces", [("Willow/SM_Willow_04a", 0), ("Boxthorn/SM_Boxthorn03", 0), ("Willow/SM_Willow_03a", 0)]),
    "buisson_caduc_bas": ("jeune chêne blanc, prunellier ou cornouiller", [("Willow/SM_Willow_04a", 0.05), ("Willow/SM_Willow_03a", 0)]),
    "buisson_caduc": ("buisson de chêne blanc", [("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo03", 0), ("BlackmapleMonteCarlo/SM_BlackmapleMonteCarlo02", 0)]),
}
FEUILLU_AU_SOL = {"SM_Boxthorn01", "SM_Boxthorn02", "SM_Boxthorn03", "SM_AleppoPine06", "SM_BlackmapleMonteCarlo03"}    # le tronc rajouté se perd dans le feuillage
# Troncs du projet : à l'échelle 1, 15 cm de rayon à la jonction. Fûts : la jonction (haut du fût visible) est à `long` au-dessus
# de la base, plus un cône de 0,5 m qui entre dans le modèle. Cépées (chênes en touffe) : base au sol, tiges de `long` m.
RAYON_FUT = 0.15
MODELES_DE_TRONC = {f"{g}{n}{v}": {"genre": g, "long": l, "fuite": f, "tors": v == "C", "graine": 100 * k + 10 * n + ord(v)} for k, g in enumerate(("FutPin", "FutChene"))
                    for n, l, f in ((1, 2.0, 0.035), (2, 3.6, 0.030), (3, 6.5, 0.022), (4, 11.0, 0.016), (5, 18.0, 0.012), (6, 32.0, 0.010)) for v in "ABC"}      # fuite : épaississement vers le bas, par mètre ; C : tronc tors, en S ou en arc
# NDO (29/12/2026) : fûts courbés. Mesurée sur les photos (inclinaison_troncs.py), la pente du bas des troncs n'a aucun rapport avec le décalage entre pied et houppier vu par le
# laser (corrélation 0,14) : les troncs montent presque droit, puis se courbent vers la lumière. Le bas (DROIT) est droit, le haut déporté de cette part de la longueur.
ARCS, ARCS_TORS, DROIT = {"D": 0.07, "E": 0.14, "F": 0.23}, {"G": 0.07, "H": 0.14, "I": 0.23}, 0.40; DEPORT_MAX = 0.34          # DEPORT_MAX : décalage du houppier rattrapé par le tronc, par mètre de hauteur
MODELES_DE_TRONC |= {f"{g}{n}{v}": {"genre": g, "long": l, "fuite": f, "tors": v in ARCS_TORS, "arc": a, "graine": 1000 * k + 10 * n + ord(v)} for k, g in enumerate(("FutPin", "FutChene"), 3)
                     for n, l, f in ((1, 2.0, 0.035), (2, 3.6, 0.030), (3, 6.5, 0.022), (4, 11.0, 0.016), (5, 18.0, 0.012), (6, 32.0, 0.010)) for v, a in (ARCS | ARCS_TORS).items()}
MODELES_DE_TRONC |= {f"Cepee{v}": {"genre": "Cepee", "long": 3.0, "graine": 900 + ord(v), "tiges": t} for v, t in (("A", 2), ("B", 3), ("C", 4))}
# plusieurs gros troncs partant du même pied (bouquets de chênes, pins en V) : essence, nombre de troncs, longueur
MODELES_DE_TRONC |= {f"Bouquet{g}{n}{k}": {"genre": "Bouquet", "long": l, "tiges": n, "rayon": r, "ouverture": o, "graine": 950 + 100 * i + 10 * n + k}
                     for i, (g, r, T, L_) in enumerate((("Chene", 0.125, (2, 3, 4), ((2.4, 0.24), (3.8, 0.21), (6.0, 0.16), (9.0, 0.12))), ("Pin", 0.17, (2, 3), ((4.5, 0.15), (8.0, 0.10), (13.0, 0.07))))) for n in T for k, (l, o) in enumerate(L_)}
# chênes qui fourchent (29/12/2026) : sur les photos, la plupart des chênes se divisent à deux mètres du sol en deux ou trois branches maîtresses visibles ; un fût droit sous un houppier
# en boule faisait une colonne (PK 602). `fourche` : hauteur de la division ; `membres` : (part du rayon, écart au départ en degrés) ; FOURCHUS : part des chênes sans autre lecture.
FOURCHUS = {"": 0.90, "S": 0.45}                                  # relevé sur seize troncs tirés au sort : la moitié fourche ; la règle n'en voit qu'un sur trois (feuillage trop bas, houppier qui montre son propre tronc)
MODELES_DE_TRONC |= {f"FourcheChene{n}{v}": {"genre": "Fourche", "long": l, "fourche": h, "membres": q, "graine": 2000 + 10 * n + ord(v)} for n, l, h in ((1, 4.5, 1.7), (2, 7.0, 2.2), (3, 10.5, 3.0))
                     for v, q in (("A", ((0.78, 24), (0.66, 30))), ("B", ((0.82, 12), (0.60, 38))), ("C", ((0.66, 24), (0.62, 28), (0.55, 30))))}
# grands arbres morts, sans feuillage, à leur vraie taille à l'échelle 1 (data/reference/arbres_remarquables.json)
MODELES_DE_TRONC |= {"PinMort": {"genre": "Mort", "long": 11.0, "graine": 954}, "CheneMort": {"genre": "Mort", "long": 5.0, "graine": 957}, "AmandierNu": {"genre": "Nu", "long": 6.2, "graine": 961}}


def nom_de_tronc(m):
    return f"SM_NotreDameDOrgnon{m}"


@lru_cache(maxsize=1)
def formes():
    """{maillage : (dossier du jeu, hauteur, dix rayons, part du tronc nu, rayon au pied)}, en mètres, à l'échelle 1."""
    P = {n: v for ms in json.loads((RELEVES / "profils_arbres.json").read_text(encoding="utf-8"))["familles"].values() for n, v in ms.items()}
    D = {}
    for d, ms in json.loads((RELEVES / "maillages_vegetation.json").read_text(encoding="utf-8"))["dossiers"].items():
        for m, v in ms.items():
            D[m] = (d, *v)
    out = {}
    for m, (d, h, l) in D.items():
        if m in P:
            r = np.array(P[m]["rayons_m"], float); H = float(P[m]["haut_m"])
        else:
            H = h / 100; r = np.interp((np.arange(10) + 0.5) / 10, [0, 0.15, 0.4, 0.8, 1], [0.55, 0.9, 1.0, 0.75, 0.3]) * l / 200
        nu = 0.1 * int(np.argmax(r > 0.4 * r.max())); out[m] = (d, H, r, nu, float(r[0]))
    return out | genets.profils()


# --- repères de la route (identiques dans le cloud et sur le PC) ------------------------------------------
def bords():
    import csv
    r = list(csv.DictReader(open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8")))
    return np.array([float(x["pk_m"]) for x in r]), {k: np.array([[float(x[f"{a}_{k}"]) for a in "xyz"] for x in r]) for k in ("axe", "gauche", "droite")}


def au_bord(xy, B):
    """(PK final, écart à l'axe, distance au bord de l'enrobé du même côté, altitude de la route)."""
    import pk_releve
    pk, t = pk_releve.reperer(xy); s, L = B; demi = {k: np.interp(pk, s, np.linalg.norm(L[k][:, :2] - L["axe"][:, :2], axis=1)) for k in ("gauche", "droite")}
    return pk, t, np.abs(t) - np.where(t < 0, demi["gauche"], demi["droite"]), np.interp(pk, s, L["axe"][:, 2])


def vers_l_exterieur(pk, t):
    """Vecteurs unitaires (n, 2) qui s'éloignent de l'axe, du côté de chaque point."""
    import pk_releve
    a = pk_releve._axe("final"); i = np.clip(np.searchsorted(a["s"], pk), 0, len(a["s"]) - 1)
    return a["N"][i] * np.where(np.asarray(t) < 0, -1.0, 1.0)[:, None]


# --- choix du modèle ---------------------------------------------------------------------------------------
def habiller(essence, H, base, R, bord, dz, surplomb, cote, rng, arbre=True):
    """Modèle, échelle et rehausse de n plantes de même essence.
    H, base, R : hauteur, premières branches, rayon (m) ; bord : distance du pied au bord de l'enrobé ; dz : altitude du pied moins celle de
    la route ; surplomb : ce dont la vraie cime dépasse sur l'enrobé ; cote (n, 10) : déplacement de l'axe de l'arbre vers la route, par dixième
    de hauteur (arbre penché). Renvoie un dict de tableaux ; `ok` faux : aucun modèle ne tient."""
    F = formes(); table = (MODELES if arbre else BUISSONS)[essence][1]; n = len(H); H, base, R = np.maximum(H, 0.25), np.asarray(base, float), np.maximum(R, 0.12)
    rh = np.array([0, 0.06, 0.12, 0.2, 0.28, 0.36, 0.45, 0.55, 0.65]) if arbre else np.array([0.0]); mieux = np.full(n, np.inf); sortie = {"modele": np.zeros(n, int), "echelle": np.zeros(n), "rehausse": np.zeros(n)}
    k10 = (np.arange(10) + 0.5) / 10; r_vrai = np.clip(0.0125 * H + 0.02, 0.04, 0.30)
    e0, e1 = (0.18, 1.6) if arbre else (0.12, 2.3 if essence == "buisson_sous_bois" else 1.7)
    for q, (chemin, malus) in enumerate(table):
        m = chemin.rsplit("/", 1)[1]; _, hm, prof, nu, r0 = F[m]; gris = rng.uniform(0, 0.22, n)
        for z in rh:
            for red in ((1.0,) if arbre else (1.0, 0.75, 0.55)):
                zo = z * H; s = red * (H - zo) / hm; rm = prof.max() * s; b = zo + nu * hm * s
                c = malus + gris + np.abs(np.log(rm / R)) + 1.3 * np.abs(b - base) / np.maximum(H, 1.0) + 0.12 * (z > 0) + 0.25 * z + 0.9 * np.maximum(np.abs(np.log(np.maximum(s, 1e-3))) - 1.1, 0) + (1 - red)
                if z > 0 and m not in FEUILLU_AU_SOL:                      # pied du modèle trop épais pour être posé en l'air
                    c = c + 0.5 * np.maximum(r0 * s / r_vrai - 1.7, 0)
                c = np.where((s < e0) | (s > e1), c + 3.0, c)
                if arbre:
                    # rien sur l'enrobé sous DEGAGE_M ; plus haut, au plus le vrai surplomb et SURPLOMB_M
                    zt = zo[:, None] + k10[None] * hm * s[:, None] + dz[:, None]; dep = prof[None] * s[:, None] - (bord[:, None] - cote); bas = zt < DEGAGE_M
                    c = c + 4.0 * np.where(bas, np.maximum(dep - ENTRE_M, 0), np.maximum(dep - np.maximum(surplomb, 0)[:, None] - SURPLOMB_M, 0)).max(1)
                else:
                    c = c + 6.0 * np.maximum(rm * 0.9 - np.maximum(bord, 0) - 0.12, 0)
                g = c < mieux; mieux = np.where(g, c, mieux); sortie["modele"][g] = q; sortie["echelle"][g] = s[g]; sortie["rehausse"][g] = zo[g]
    sortie["cout"] = mieux; noms = [c for c, _ in table]; sortie["maillage"] = np.array([f"/Game/{genets.DOSSIER}/{c[6:]}" if c.startswith("Genet/") else f"/Game/{(ARBRES if not c.startswith('Willow') else SOL)}{c}" for c in noms], dtype=object)[sortie["modele"]]
    if essence == "buisson_genet":
        sortie["maillage"] = genets.alleger(sortie["maillage"], bord)
    # débord qui reste après le meilleur choix : sous DEGAGE_M, sur l'enrobé
    P = np.array([F[c.rsplit("/", 1)[1]][2] for c in noms])[sortie["modele"]]; hm = np.array([F[c.rsplit("/", 1)[1]][1] for c in noms])[sortie["modele"]]; s = sortie["echelle"]
    zt = sortie["rehausse"][:, None] + k10[None] * (hm * s)[:, None] + dz[:, None]; dep = P * s[:, None] - (bord[:, None] - cote); sortie["debord_bas"] = np.where(zt < DEGAGE_M, dep, -9).max(1); sortie["rayon"] = P.max(1) * s; sortie["haut_modele"] = hm * s
    return sortie


# Bas du feuillage : le laser vient d'en haut et voit mal le dessous des chênes ; sur les photos, prises de la route, leur
# feuillage descend bien plus bas que les « premières branches » mesurées, surtout celui des chênes verts.
DESCENTE = {"chene_vert": 0.35, "genevrier": 0.2, "olivier": 0.6, "pin_alep": 1.0, "pin_sylvestre": 1.0, "cypres": 0.0, "autre:cedre": 0.6}          # part gardée ; 0,6 pour les autres feuillus
ELANCE = {"pin_alep": 0.12, "pin_sylvestre": 0.12, "cypres": 0.06}                                                                 # rayon / hauteur au moins ; 0,15 pour les autres


def diametre(essence, H):
    """Diamètre courant d'un tronc que les photos ne donnent pas : taillis serré, donc fûts minces."""
    return np.where(np.asarray(H) > 0, (0.017 if "pin" in essence else 0.013) * np.asarray(H, float) + 0.03, 0.05)


PAS_ENCORE_JAUNI = 0.40   # part des feuillus dont le modèle est l'érable ordinaire du jeu au lieu de celui de Monte-Carlo (jaune vif, vu en jeu)


def encore_verts(pk, t, b):
    """Vrai pour les arbres que la vidéo de novembre montre encore verts (plantes_corrigees.json, « encore_verts »)."""
    import json
    from pathlib import Path
    f = Path(__file__).resolve().parents[1] / "data" / "reference" / "plantes_corrigees.json"; out = np.zeros(len(pk), bool)
    for e in json.loads(f.read_text(encoding="utf-8")).get("encore_verts", []) if f.exists() else []:
        out |= (np.asarray(pk) >= e["pk0_m"]) & (np.asarray(pk) <= e["pk1_m"]) & ((np.asarray(t) < 0) == (e["cote"] == "gauche")) & (np.asarray(b) <= e["bord_max_m"])
    return out


def saison(chemin, xy, vert=False):
    """Vidéo de la course (13/11/2026) : les chênes blancs sont verts, jaunes et orangés par taches. L'érable de Monte-Carlo, seul, faisait un bois tout jaune ; quatre
    arbres sur dix, par bouquets de douze mètres, prennent le même arbre dans sa version ordinaire (teinte à vérifier en jeu)."""
    import zlib
    if "BlackmapleMonteCarlo" not in chemin:
        return chemin
    if vert:                                                          # arbre que la vidéo de novembre montre encore vert (plantes_corrigees.json, « encore_verts »)
        return chemin.replace("BlackmapleMonteCarlo", "Blackmaple")
    h = lambda *a: zlib.crc32(("saison:%d:%d:%d" % a).encode()) % 1000 / 1000  # noqa: E731
    v = 0.6 * h(12, int(xy[0] // 12), int(xy[1] // 12)) + 0.4 * h(1, int(xy[0] * 2), int(xy[1] * 2)); return chemin.replace("BlackmapleMonteCarlo", "Blackmaple") if v < 0.42 + 0.6 * (PAS_ENCORE_JAUNI - 0.42) else chemin


def entier(essence, H, base, R, rng):
    """Arbre lointain (24 m du bord et plus) : un seul modèle, posé au sol à sa vraie hauteur, le plus proche en largeur. Pas de tronc
    ajouté : un petit feuillage en haut d'un long fût (premier essai) se voyait de loin comme une sucette."""
    F = formes(); mieux = None; H = max(H, 0.6)
    for chemin, malus in MODELES[essence][1]:
        _, hm, prof, nu, _ = F[chemin.rsplit("/", 1)[1]]; s = H / hm; c = malus + rng.uniform(0, 0.30) + 0.8 * abs(math.log(s * prof.max() / max(1.35 * R, 0.16 * H))) + 0.6 * abs(nu - 0.7 * min(base / H, 0.8)) + 1.5 * max(abs(math.log(s)) - 0.75, 0)
        if mieux is None or c < mieux[0]:
            mieux = (c, chemin, s)
    return [(f"/Game/{ARBRES}{mieux[1]}", mieux[2], 0.0, 0.0, 1.0)]


def etager(essence, H, base, R, bord, dz, surplomb, vers, etages, rng, vrai=None, decale=(0.0, 0.0), r_tronc=0.0, penche=0.0, mini=0.0, sans_tronc=False, mesure=False):
    """Feuillage d'UN arbre : de un à `etages` modèles du jeu empilés le long du tronc, du haut vers le bas. Les arbres de ces bois serrés
    sont hauts et étroits, les modèles du jeu larges : posé à la bonne largeur, un seul modèle ne ferait qu'un plumet en haut d'un mât.
    vers : décalage de l'axe vers la route, en m par m de hauteur (arbre penché) ; vrai : avancée mesurée des branches au-dessus de l'enrobé
    selon la hauteur (gabarit_vegetation.avancee) ; decale : (longueur, part vers la route) de ce qui sépare encore l'axe penché du vrai
    houppier à mi-hauteur ; r_tronc : rayon du vrai tronc ; penche : degrés ;
    mini : hauteur sous laquelle les photos montrent un tronc derrière ou dans ce houppier (troncs_photos.degager) : pas de feuillage plus bas.
    sans_tronc : morceau de houppier d'un voisin, sans tronc à nous dessous ; mesure : tronc au penchant mesuré, le houppier est à son bout (tout le décalage s'applique).
    Un modèle posé en l'air montre son propre tronc, coupé net : pour les étages du bas et les morceaux de houppier, on préfère les modèles
    feuillus jusqu'au pied, sauf si notre tronc cache cette coupe (tour 1, PK 101 : un moignon de 55 cm de large pendait à 6 m de la route).
    Renvoie [(chemin du modèle, échelle, hauteur du pied du modèle, recul vers l'extérieur, part du décalage)], du plus haut au plus bas."""
    F = formes(); table = MODELES[essence][1]; H = max(H, 0.6); bt = DESCENTE.get(essence, 0.6) * min(base, 0.8 * H); k10 = (np.arange(10) + 0.5) / 10
    bt = 0.0 if H < 4.0 and "pin" not in essence or bt < 0.45 else bt; bt = max(bt, min(mini, 0.62 * H)); Rw = min(max(1.12 * R, ELANCE.get(essence, 0.15) * H), (0.45 if "pin" in essence else 0.55) * H + 0.3); haut, L = H, []

    def limite(z, f):
        """Rayon permis vers la route, à la hauteur z au-dessus du pied, pour une part f du décalage."""
        libre = np.where(z + dz < DEGAGE_M, ENTRE_M, max(surplomb, 0.0) + SURPLOMB_M); libre = libre if vrai is None else np.maximum(libre, ENTRE_M + vrai(z + dz)); return bord - vers * z - decale[1] * f + libre

    def part(nu, visible, pied, zc):
        """Part du décalage appliquée à un étage : l'axe s'écarte avec la hauteur ; un tronc du modèle, s'il se voit, doit tomber sur le nôtre ou au vrai pied."""
        if mesure:
            return 1.0
        f = min(max(zc / (0.62 * H), 0.0), 1.0)
        return f if not visible or decale[0] < 0.05 else 0.0 if pied < 0.1 else min(f, max(math.tan(math.radians(TRONC_PENCHE_MAX)) - math.tan(math.radians(penche)), 0.0) * pied / decale[0])
    while True:
        mieux = None; reste = haut - bt
        for chemin, malus in table:
            court = chemin.rsplit("/", 1)[1]; _, hm, prof, nu, r0 = F[court]; r0 = min(r0, float(prof[1])) if nu > 0 else r0; rm = prof.max(); plein = min(reste / ((1 - nu) * hm), haut / hm)                     # `plein` : tout le feuillage qui reste, en un modèle
            s = plein if plein * rm <= 1.35 * Rw else min(plein, Rw / rm * rng.uniform(0.92, 1.12)); s = min(max(s, 0.10), 1.7); recul = 0.0
            for _ in range(4):                                                                                                                  # rien sur l'enrobé sous DEGAGE_M : reculer un peu, puis réduire cet étage
                z = haut - hm * s + k10 * hm * s; f = part(nu, not L and nu > 0 and court not in FEUILLU_AU_SOL, max(haut - hm * s, 0.0), haut - 0.45 * hm * s); dep = prof * s - limite(np.maximum(z, 0), f); pire = float(dep.max())
                if pire <= recul:
                    break
                if L or H < 5.0 or bt == 0:
                    recul = min(pire, 1.3 if L else 0.7)
                if pire > recul:
                    k = int(dep.argmax()); s *= max((prof[k] * s - (pire - recul)) / max(prof[k] * s, 1e-6), 0.55)
            pied = max(haut - hm * s, 0.0); fait = (1 - nu) * hm * s; manque = max(reste - fait, 0.0) / max(H, 1.0)
            c = malus + rng.uniform(0, 0.22) + 0.8 * abs(math.log(s * rm / Rw)) + 0.9 * manque + 0.8 * max(-math.log(s) - 1.5, 0) + 0.10 * recul
            if pied > 0.3 and nu > 0 and not L and court not in FEUILLU_AU_SOL:                                                            # tronc du modèle plus gros que le vrai : posé en l'air, il ferait une collerette sur le nôtre
                c += 0.9 * min(max(r0 * s / max(r_tronc, 0.04) - 1.15, 0.0), 1.5) if r_tronc else 0.4 * (r0 * s > 0.6)
            if pied <= 0.3 and nu > 0 and not L and court not in FEUILLU_AU_SOL and H > 5.0 and bord < 12.0:                                   # 29/12/2026 : arbre entier du jeu au tronc nu bien plus gros que le vrai (PK 2105 g : un fût de 1 m au ras de la route)
                c += 0.9 * min(max(r0 * s / max(r_tronc, 0.06) - 1.35, 0.0), 1.6)
            if not L and not sans_tronc and H > 6.0 and pied > 0.12 * H:
                c += PIN_ADULTE.get(court, 0.0)
            if pied > 0.3 and nu > 0 and (L or sans_tronc):                                                                                    # tronc coupé en l'air : largeur qui dépasse du nôtre
                ecart = 0.0 if sans_tronc or mesure or not L else decale[0] * abs(part(nu, False, pied, haut - 0.45 * hm * s) - min(pied / cible, 1.0))      # notre tronc va du pied au houppier de tête : à cette hauteur, il passe à `ecart` de l'axe de l'étage
                c += MOIGNON * min(min(max((recul + ecart if L else 0.0) + r0 * s - (0.0 if sans_tronc else r_tronc), 0.0), 2 * r0 * s) / 0.10, 2.0)
            f = part(nu, not L and nu > 0 and court not in FEUILLU_AU_SOL, pied, haut - 0.45 * hm * s)
            if mieux is None or c < mieux[0]:
                mieux = (c, chemin, s, pied, recul, nu, hm, f)
        _, chemin, s, pied, recul, nu, hm, f = mieux
        if not L:
            cible = vise(chemin.rsplit("/", 1)[1], s, pied, 2)
        L.append((f"/Game/{ARBRES}{chemin}", s, pied, recul, f)); bas = pied + nu * hm * s; suite = bas + 0.32 * (1 - nu) * hm * s
        if len(L) >= etages or bas - bt < max(0.12 * H, 0.5) or suite < 0.9 or suite >= haut - 0.15:
            return L
        haut = suite


def vise(court, s, pied, etages):
    """Hauteur (au-dessus du sol) où notre tronc rejoint l'axe du modèle de tête : au pied du modèle s'il montre son propre tronc, sinon plus haut, dans son feuillage."""
    F = formes()[court]; return max(pied + (0.0 if court not in FEUILLU_AU_SOL and (etages == 1 or F[3] > 0) else 0.30 * F[1] * s), 0.5)


def tronc(L, H, essence, diam, alea, penche, forme=""):
    """(modèle de tronc, échelle, hauteur de sa base au-dessus du pied) sous le feuillage étagé L ; None s'il n'en faut pas.
    forme : B2, B3, B4 = autant de gros troncs partant du pied ; S = tronc tors (lu sur les photos, ou tiré au sort dans les mêmes proportions)."""
    F = formes(); m, s0, pied = L[0][:3]; m = m.rsplit("/", 1)[1]; bas = min(e[2] for e in L)
    if pied < 0.10:
        return None
    hm, r0 = F[m][1], min(F[m][4], float(F[m][2][1])) if F[m][3] > 0 else F[m][4]; d = diam if diam and np.isfinite(diam) else float(diametre(essence, H)); r = min(max(0.5 * d, 0.03), 0.42); penche = max(math.cos(math.radians(penche)), 0.8)
    conifere = "pin" in essence or "cedre" in essence
    if forme[:1] == "B":
        haut = pied + (0.30 if m in FEUILLU_AU_SOL or len(L) > 1 else 0.06) * hm * s0; g = "Pin" if conifere else "Chene"; n = min(int(forme[1]), 3 if conifere else 4)
        for k in range(3 if conifere else 4):
            q = MODELES_DE_TRONC[f"Bouquet{g}{n}{k}"]; s = min(max(r / q["rayon"], 0.45), 1.6)
            if q["long"] * s >= haut:
                break
        return f"Bouquet{g}{n}{k}", max(s, haut / q["long"]), 0.0
    if len(L) == 1 and "pin" not in essence and pied < 3.2 and alea < 0.5 and H < 9.5 and F[m][3] == 0 and not (diam and np.isfinite(diam) and diam > 0.24):      # tiges écartées : le tronc coupé d'un modèle au pied nu pendrait au milieu
        haut = pied + 0.35 * hm * s0; v = "ABC"[int(alea / 0.5 * 3) % 3]; return f"Cepee{v}", haut / MODELES_DE_TRONC[f"Cepee{v}"]["long"], 0.0
    if not conifere and r >= 0.05 and m in FEUILLU_AU_SOL and (alea * 53) % 1 < FOURCHUS.get(forme, 0.0):             # les branches maîtresses entrent dans le feuillage ; la fourche reste visible dessous
        haut = pied + 0.22 * hm * s0; v = "ABC"[int(alea * 101) % 3]
        for n, large in ((1, 1.0), (2, 1.0), (3, 1.0), (3, 1.25)):
            q = MODELES_DE_TRONC[f"FourcheChene{n}{v}"]; s = large * r / 1.03 / RAYON_FUT
            if q["long"] * s >= haut and q["fourche"] * s <= bas + 0.3:
                return f"FourcheChene{n}{v}", s, 0.0
    if m in FEUILLU_AU_SOL or len(L) > 1:
        jonction = pied + 0.30 * hm * s0                                          # le tronc monte dans le feuillage
        raccord = 0.0
    else:
        jonction = pied + 0.01 * hm * s0; raccord = 0.95 * r0 * s0                             # le fût rejoint le tronc du modèle
    g = "FutPin" if conifere else "FutChene"; besoin = jonction / penche + 0.35; v = "C" if forme == "S" else "AB"[int(alea * 97) % 2]
    for n in (1, 2, 3, 4, 5, 6):                                                               # le vrai rayon se retrouve à 1 m du sol, jamais plus de 1,1 fois
        d = MODELES_DE_TRONC[f"{g}{n}{v}"]; long = d["long"]; s = min(max(r / 1.03 - RAYON_FUT * d["fuite"] * max(jonction - 1.0, 0.0), 0.6 * r, raccord), max(1.10 * r, min(1.02 * r0 * s0, 1.6 * r) if raccord else 0.0)) / RAYON_FUT
        if long * s >= besoin:
            break
    s = max(s, besoin / long)
    return f"{g}{n}{v}", s, jonction - long * s


def _cambrure(l, long, arc):
    """Déport (m, à l'échelle 1) d'un fût courbé à la distance l de sa base."""
    v = np.clip((np.asarray(l, float) / long - DROIT) / (1 - DROIT), 0, 1); return arc * long * (2 * v ** 2 - v ** 3)


def courber(T, w, haut, pente, sur=False):
    """Tronc T = (modèle, échelle, base) mené du pied à l'axe du houppier, décalé de w (Est, Nord, en m) à la hauteur `haut`. Il part du pied avec la pente `pente` (m par m, vue sur les
    photos ou tirée au sort autour de la verticale) et se courbe au-dessus ; `sur` : pente mesurée, qui peut être forte. Renvoie (modèle, échelle, base, lacet, tangage, roulis), angles d'Unreal."""
    m, s, base = T; d = np.asarray(w, float) / max(haut, 0.5); q = d - pente; nq = float(np.hypot(*q)); L = MODELES_DE_TRONC[m]["long"]; unite = float(_cambrure((max(haut, 0.5) - base) / s, L, 1.0)) * s / max(haut, 0.5); k, maxi = 0.0, TRONC_PENCHE_MAX          # unite : déport au raccord, par mètre de hauteur, pour un arc de 1
    if m[:3] != "Fut":                                           # plusieurs tiges qui s'écartent : l'ensemble penche peu
        maxi = 12.0
    elif m[-1] in "ABC":
        v, k = min((("", 0.0), *(ARCS_TORS if m[-1] == "C" else ARCS).items()), key=lambda a: abs(a[1] * unite - nq))
        if k:
            m, maxi = m[:-1] + v, 24.0 if sur else 16.0
    tau = d - (k * unite / nq) * q if k else d; nt = float(np.hypot(*tau)); tau = tau * min(1.0, math.tan(math.radians(maxi)) / max(nt, 1e-6)); a = q / nq if k else tau / nt if nt > 0.02 else np.array([1.0, 0.0])
    p = -math.atan(float(tau @ a)); r = math.atan(float(tau @ (a[1], -a[0])) * math.cos(p)); return m, s, base, math.degrees(math.atan2(-a[1], a[0])), math.degrees(p), math.degrees(r)


def trace_du_tronc(r, h):
    """Déport (Est, Nord, en m) de l'axe du tronc de la ligne r d'arbres.csv, aux hauteurs h au-dessus du pied."""
    d = MODELES_DE_TRONC[r["tronc"]]; s, base = float(r["tronc_echelle"]), float(r["tronc_base_m"]); p, l, o = (math.radians(float(r.get(k) or 0)) for k in ("tronc_tangage_deg", "tronc_lacet_deg", "tronc_roulis_deg")); h = np.asarray(h, float)
    a = np.array([math.cos(l), -math.sin(l)]); x = math.tan(-p) * h + (_cambrure((h - base) / s, d["long"], d["arc"]) * s if d.get("arc") else 0.0); return np.outer(x, a) + np.outer(math.tan(o) / math.cos(p) * h, (a[1], -a[0]))


_TIGES = {}               # nom d'un bouquet -> axes de ses troncs (n, 3), dans le repère du modèle (hauteur en Y)


def axes_des_troncs(r, h):
    """Déports (Est, Nord, en m) de chaque tronc de la ligne r d'arbres.csv, aux hauteurs h : un seul pour un fût, un par tronc pour un bouquet (ils s'écartent du pied)."""
    m = r["tronc"]; T = trace_du_tronc(r, h)
    if MODELES_DE_TRONC[m]["genre"] not in ("Bouquet", "Fourche"):
        return [T]
    if m not in _TIGES:
        forme_de_tronc(m)
    s, l = float(r["tronc_echelle"]), math.radians(float(r.get("tronc_lacet_deg") or 0)); y = (np.asarray(h, float) - float(r["tronc_base_m"])) / s
    return [T + s * (np.outer(np.interp(y, F[:, 1], F[:, 0]), (math.cos(l), -math.sin(l))) + np.outer(np.interp(y, F[:, 1], F[:, 2]), (-math.sin(l), -math.cos(l)))) for F in _TIGES[m]]


def forme_de_tronc(m):
    """Maillage d'un tronc du projet : positions (Y vers le haut), normales, UV (1 = 1 m), triangles ; base à Y = 0, axe au milieu."""
    d = MODELES_DE_TRONC[m]; rng = np.random.default_rng(d["graine"]); L = d["long"]; V, N, U, T, k0 = [], [], [], [], 0

    def tige(P, r, cotes):
        nonlocal k0
        n = len(P); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); u = np.cross(t, [0.0, 0.0, 1.0]); u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(t, u)
        a = np.linspace(0, 2 * math.pi, cotes + 1); bosse = 1 + 0.07 * np.sin(3 * a[:-1] + rng.uniform(0, 6)) + rng.normal(0, 0.03, cotes); bosse = np.append(bosse, bosse[0])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); R = r[:, None] * bosse[None] * (1 + rng.normal(0, 0.02, (n, 1)))
        dir_ = np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * w[:, None]; V.append((P[:, None] + R[:, :, None] * dir_).reshape(-1, 3)); N.append(dir_.reshape(-1, 3))
        tour = max(1, round(2 * math.pi * float(r.mean()) / 0.45)); U.append(np.stack(np.broadcast_arrays((a / (2 * math.pi) * tour)[None], (s / 0.9)[:, None]), -1).reshape(-1, 2))
        i, j = np.meshgrid(np.arange(n - 1), np.arange(cotes), indexing="ij"); q = lambda x, y: k0 + x * (cotes + 1) + y  # noqa: E731
        T.append(np.stack([q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j), q(i + 1, j + 1), q(i, j + 1)], -1).reshape(-1, 3)); k0 += n * (cotes + 1)

    def branche(p0, dir_, long, r0, r1, chute, m=6):             # chute < 0 : la branche se redresse
        u = np.linspace(0, 1, m)[:, None]; dir_ = np.asarray(dir_, float) / np.linalg.norm(dir_); tige(p0 + dir_ * long * u + np.array([0, -chute, 0]) * u ** 2 + np.cumsum(rng.normal(0, 0.012 * long, (m, 3)), 0) * u, np.linspace(r0, r1, m), 5 if r0 < 0.05 else 8)

    def ramure(F, r, nb, k0_, pin):                              # branches qui partent du haut d'un tronc F de rayon r : charpentières d'un chêne, branches sèches d'un pin
        a0 = rng.uniform(0, 2 * math.pi); s = np.linspace(0, 1, len(F))
        for i in range(nb):
            u = rng.uniform(k0_, 0.97); q = np.array([np.interp(u, s, F[:, j]) for j in range(3)]); a = a0 + 2 * math.pi * (i + rng.uniform(-0.25, 0.25)) / nb; e = min(max(L / 5.0, 0.55), 1.0)
            if pin:
                branche(q, (math.cos(a), rng.uniform(-0.05, 0.45), math.sin(a)), e * rng.uniform(0.5, 1.6), 0.19 * r, 0.05 * r, rng.uniform(0.0, 0.35) * e)
            else:
                branche(q, (math.cos(a), rng.uniform(0.7, 1.5), math.sin(a)), e * rng.uniform(1.1, 2.0), rng.uniform(0.40, 0.58) * r, 0.14 * r, -0.25 * e, 7)

    if d["genre"] == "Cepee":
        a0 = rng.uniform(0, 2 * math.pi)
        for i in range(d["tiges"]):
            a = a0 + 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / d["tiges"]; y = np.linspace(-0.25, L, 8); e = 0.10 + (0.12 + 0.05 * rng.uniform()) * np.maximum(y, 0) + 0.02 * np.maximum(y, 0) ** 2 * rng.uniform(-1, 1)
            c = np.cumsum(rng.normal(0, 0.025, (8, 2)), 0); c -= c[1]; tige(np.column_stack([e * math.cos(a) + c[:, 0], y, e * math.sin(a) + c[:, 1]]), rng.uniform(0.045, 0.085) * np.interp(y, [-0.25, 0.1, L], [1.5, 1.15, 0.6]), 7)
    elif d["genre"] == "Bouquet":                                # troncs qui s'écartent dès le pied, puis se redressent
        a0 = rng.uniform(0, 2 * math.pi); n = 12 if L < 7 else 16; pin = "Pin" in m; _TIGES[m] = []
        for i in range(d["tiges"]):
            a = a0 + 2 * math.pi * (i + rng.uniform(-0.12, 0.12)) / d["tiges"]; y = np.linspace(-0.30, L, n); h = np.maximum(y, 0); o = d["ouverture"] * rng.uniform(0.7, 1.35); e = 0.95 * d["rayon"] + o * h * (1.15 - 0.25 * h / L); r = d["rayon"] * rng.uniform(0.82, 1.1)
            c = np.cumsum(rng.normal(0, 0.022, (n, 2)), 0); c -= c[1]; F = np.column_stack([e * math.cos(a) + c[:, 0], y, e * math.sin(a) + c[:, 1]]); _TIGES[m].append(F); tige(F, r * np.interp(y, [-0.30, 0.15, 0.8, L], [1.5, 1.22, 1.0, 0.72]), 10); ramure(F, r, 2, 0.55, pin)
    elif d["genre"] == "Fourche":                                # chêne : tronc court, puis deux ou trois branches maîtresses qui s'écartent et se redressent
        hf = d["fourche"]; y = np.linspace(-0.30, hf, 8); c = np.cumsum(rng.normal(0, 0.020, (8, 2)), 0); c -= c[1]; F = np.column_stack([c[:, 0], y, c[:, 1]]); _TIGES[m] = []; a0 = rng.uniform(0, 2 * math.pi); f0 = F[-1] - [0, 0.16, 0]
        tige(F, RAYON_FUT * np.interp(y, [-0.30, 0.15, 0.9, hf - 0.3, hf], [1.55, 1.22, 1.0, 1.0, 0.92]), 10)
        for i, (q, ecart) in enumerate(d["membres"]):
            a = a0 + 2 * math.pi * (i + rng.uniform(-0.10, 0.10)) / len(d["membres"]); lm = L - f0[1]; u = np.linspace(0, 1, 11); e = math.tan(math.radians(ecart)) * min(lm, 6.0) * (u - 0.42 * u ** 2); c = np.cumsum(rng.normal(0, 0.030 * math.sqrt(lm / 6), (11, 2)), 0); c -= c[0]
            G = np.column_stack([f0[0] + e * math.cos(a) + c[:, 0], f0[1] + lm * u, f0[2] + e * math.sin(a) + c[:, 1]]); _TIGES[m].append(np.vstack([F[:-1], G[1:]])); tige(G, RAYON_FUT * q * np.interp(u, [0, 0.12, 1], [1.12, 1.0, 0.42]), 9); ramure(G, RAYON_FUT * q, 3, 0.28, False)
    elif d["genre"] == "Mort":                                   # fût, fourche, branches mortes nues
        k = L / 11.0; y = np.linspace(-0.4, L, 14); c = np.column_stack([0.10 * np.sin(y / 3.1), 0.08 * np.sin(y / 2.3 + 1)]); F = np.column_stack([c[:, 0] - c[0, 0], y, c[:, 1] - c[0, 1]]); tige(F, np.interp(y, [-0.4, 0.3, L], [0.26, 0.20, 0.135]), 11); f0 = F[-1] - [0, 0.12, 0]
        bouts = [(np.array([0.10, 1.0, 0.05]), 7.0), (np.array([-0.50, 1.0, 0.18]), 6.0)] if m == "PinMort" else [(np.array([0.25, 1.0, 0.10]), 6.5), (np.array([-0.75, 1.0, 0.30]), 6.0), (np.array([0.45, 1.0, -0.75]), 4.5)]
        for dir_, long in bouts:
            branche(f0, dir_, long, 0.110, 0.025, 0.35, 9); q0 = dir_ / np.linalg.norm(dir_)
            for i in range(4):                                   # rameaux le long des grosses branches
                u = rng.uniform(0.25, 0.95); a = rng.uniform(0, 2 * math.pi); branche(f0 + q0 * long * u, (math.cos(a), rng.uniform(0.2, 1.0), math.sin(a)), rng.uniform(0.9, 2.2), rng.uniform(0.022, 0.036), 0.006, rng.uniform(-0.2, 0.5))
        for i in range(8 if m == "PinMort" else 4):
            h = rng.uniform(0.55, 0.97) * L; a = rng.uniform(0, 2 * math.pi); branche(np.array([np.interp(h, y, F[:, 0]), h, np.interp(h, y, F[:, 2])]), (math.cos(a), rng.uniform(0.0, 0.6), math.sin(a)), rng.uniform(1.2, 3.0), rng.uniform(0.022, 0.040), 0.007, rng.uniform(0.2, 0.9))
    elif d["genre"] == "Nu":                                     # amandier sans feuilles : tronc court, fourche basse, ramure fine et étalée
        y = np.linspace(-0.3, 1.5, 8); F = np.column_stack([0.05 * np.sin(y * 1.7), y, 0.04 * np.sin(y * 2.2 + 1)]); tige(F, np.interp(y, [-0.3, 0.15, 1.5], [0.22, 0.16, 0.135]), 10); f0 = F[-1] - [0, 0.10, 0]; a0 = rng.uniform(0, 2 * math.pi)
        for i, (long, pente) in enumerate(((4.6, 1.75), (4.1, 1.15), (3.7, 1.35), (3.1, 0.85))):
            a = a0 + 2 * math.pi * (i + rng.uniform(-0.15, 0.15)) / 4; q0 = np.array([math.cos(a), pente, math.sin(a)]); q0 /= np.linalg.norm(q0); branche(f0, q0, long, 0.088 if i < 2 else 0.066, 0.016, -0.10 * long, 9)
            for u in np.linspace(0.26, 0.97, 7) + rng.uniform(-0.04, 0.04, 7):
                p1 = f0 + q0 * long * u + np.array([0, 0.10 * long, 0]) * u ** 2; b = a + rng.uniform(-1.9, 1.9); q1 = np.array([math.cos(b), rng.uniform(0.35, 1.3), math.sin(b)]); q1 /= np.linalg.norm(q1); l1 = rng.uniform(0.9, 1.9) * (1.15 - 0.45 * u); branche(p1, q1, l1, 0.024 * (1.25 - 0.5 * u), 0.007, -0.08 * l1, 5)
                for v in rng.uniform(0.30, 1.0, 5):
                    e = b + rng.uniform(-1.5, 1.5); l2 = rng.uniform(0.35, 0.85); branche(p1 + q1 * l1 * v + np.array([0, 0.08 * l1, 0]) * v ** 2, (math.cos(e), rng.uniform(0.2, 1.5), math.sin(e)), l2, 0.0075, 0.003, -0.05 * l2, 3)
    else:
        n = {2.0: 5, 3.6: 7, 6.5: 9, 11.0: 12, 18.0: 16, 32.0: 24}[L] + (3 if d.get("arc") else 0); y = np.append(np.linspace(0, L, n), [L + 0.18, L + 0.5]); c = np.cumsum(rng.normal(0, 0.028, (n, 2)) * math.sqrt(L / n), 0); c -= c[-1]; c -= np.linspace(1, 0, n)[:, None] * c[0]       # droit aux deux bouts
        if d["tors"]:                                            # en S pour les chênes, en arc pour les pins, l'axe revenant aux deux bouts sous le feuillage
            u = np.linspace(0, 1, n); a = rng.uniform(0, 2 * math.pi); pin = "Pin" in m; w = (np.sin(math.pi * u) if pin else np.sin(2 * math.pi * u) * 0.7 + 0.45 * np.sin(math.pi * u)) * (0.075 if pin else 0.085) * L; c += np.column_stack([w * math.cos(a), w * math.sin(a)])
        bout, fuit = 0.0, 0.0
        if d.get("arc"):                                         # le bas monte droit, le haut part vers le houppier
            c[:, 0] += _cambrure(np.linspace(0, L, n), L, d["arc"]); bout, fuit = d["arc"] * L, d["arc"] / (1 - DROIT)
        c = np.vstack([c, [[bout + 0.18 * fuit, 0], [bout + 0.5 * fuit, 0]]]); r = RAYON_FUT * np.append(np.interp(np.linspace(0, L, n), [0, L], [1.0 + d["fuite"] * L, 1.0]), [0.80, 0.30]); F = np.column_stack([c[:, 0], y, c[:, 1]]); tige(F, r, 9); ramure(F[:n], RAYON_FUT, 4 if "Pin" in m else 3, 0.50, "Pin" in m)
    V, N, U, T = np.vstack(V), np.vstack(N), np.vstack(U), np.vstack(T).astype(np.int64); v = V[T]; f = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); neg = (f * N[T[:, 0]]).sum(1) < 0; T[neg] = T[neg][:, [0, 2, 1]]
    return V, N, U, T
