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
