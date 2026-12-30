"""Combien de touffes pour couvrir d'herbe la part du sol que montrent les photos (29/12/2026).

Une touffe du jeu est un tapis de 0,5 à 2,2 m de large : dix candidats par mètre carré gardés une fois sur trois couvraient tout, même là où les
photos ne montrent que des aiguilles et des feuilles mortes (351 bas-côtés lus à l'œil sans herbe : 54 % de couvert chez nous). On part donc de la
part à couvrir, et on en déduit la chance de garder chaque candidat (tirages indépendants : part couverte = 1 - exp(-densité x aire)).
Utilisé par 16_paquet_unreal.py (herbes_du_bord). Contrôle : la part couverte par classe de bas-côté (data/reference/releve_bords).
"""
from __future__ import annotations

import numpy as np

EFFET = 0.60              # part de son disque qu'une touffe couvre vraiment
PETITES = {True: ("GreenGrassLong02/SM_GreengrassLong02", 0.45, 0.85), False: ("DryGrass05/SM_Drygrass05", 0.38, 0.62)}          # herbe verte / sèche clairsemée : petites touffes isolées, pas de grands tapis


def densite(bord, par_metre, debut, portee):
    """Candidats par mètre carré à `bord` m du bord : `par_metre` par mètre de route et par côté, distance tirée en exponentielle."""
    return par_metre / portee * np.exp(-np.maximum(np.asarray(bord) - debut, 0.0) / portee)


def aires(largeur, echelle):
    return EFFET * np.pi * (0.5 * np.asarray(largeur) * np.asarray(echelle)) ** 2


def chance(part, rho, aire):
    """Chance de garder un candidat pour couvrir `part` du sol, avec `rho` candidats par mètre carré de `aire` m2 couverts chacun."""
    return np.clip(-np.log1p(-np.clip(part, 0.0, 0.97)) / np.maximum(rho * aire, 1e-6), 0.0, 1.0)

# 30/12/2026, tour 2 (PK 201, 802, 807, 844) : de hautes touffes dorées, couchées sur des talus de 40 à 55°, dans des sous-bois où l'œil ne lit que des feuilles
# mortes ou des aiguilles. La machine lit ces feuilles comme de l'herbe sèche. L'œil a le dernier mot : là où il n'a noté aucune herbe, plus de touffe haute et
# presque plus de touffe sèche sur la litière ; et sur les pentes raides, des touffes basses (une touffe de 80 cm y dépasse à l'horizontale).
HAUTES, MOYENNES, RAIDE_DEG = "DryGrass06/SM_Drygrass06", "DryGrass05/SM_Drygrass05", 33.0


def relire(xy, choix, ech, pente, noms, graine=3012):
    """(gardées, modèle, échelle) des touffes d'herbe après la lecture à l'œil des bas-côtés (bords_lus)."""
    import bords_lus
    import plantes_du_bord as pb
    rng = np.random.default_rng(graine); pk, t, b, _ = pb.au_bord(xy, pb.bords()); lu = bords_lus.herbe_lue(pk, t < 0); B = bords_lus.Bords(); i = B.rang(pk)
    sol = np.where(t < 0, np.asarray(B.t["g"]["sol"])[i], np.asarray(B.t["d"]["sol"])[i]); sans = (lu < 0.1) & (b < 12.0); bois = sans & np.isin(sol, ("feuilles_mortes", "aiguilles")); h, m = noms.index(HAUTES), noms.index(MOYENNES)
    u = rng.random(len(xy)); garde = ~(bois & ((choix == h) & (u < 0.92) | (choix == m) & (u < 0.72))); basse = (choix == h) & ((pente > RAIDE_DEG) | sans); choix, ech = choix.copy(), ech.copy()
    choix[basse] = m; ech[basse] = rng.uniform(0.42, 0.72, int(basse.sum())); return garde, choix, ech
