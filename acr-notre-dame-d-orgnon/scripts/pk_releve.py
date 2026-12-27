"""Passage entre les trois échelles de PK du projet (27/12/2026).

  - PK de relevé : data/reference/axe_de_releve.csv, celui des photos 360°, des planches et de tous les relevés ;
  - PK final : data/processed/chaussee_precise.csv, celui de la chaîne (étapes 8 à 16) ; plus court de 5 à 16 m, car l'axe
    passe maintenant au milieu du vrai enrobé ;
  - PK du directeur (message de départ, speciale.json) : axe BD TOPO, data/processed/axe_bdtopo_l93.csv.
Le passage se fait par les coordonnées (point de l'axe le plus proche), jamais par un décalage fixe.
"""
from __future__ import annotations

import csv
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import OUT  # noqa: E402

PAS = 0.05


@lru_cache(maxsize=4)
def _axe(nom):
    if nom == "releve":
        import chaussee_photos as cp
        pk, x, y = cp.axe()[:3]; z = np.full(len(pk), np.nan)
    elif nom == "final":
        c = list(csv.DictReader(open(OUT / "chaussee_precise.csv", encoding="utf-8")))
        pk, x, y, z = (np.array([float(r[k]) for r in c]) for k in ("pk_m", "x_axe", "y_axe", "z_axe"))
    else:
        c = list(csv.DictReader(open(OUT / "axe_bdtopo_l93.csv", encoding="utf-8")))
        pk, x, y = (np.array([float(r[k]) for r in c]) for k in ("pk_m", "x_l93", "y_l93")); z = np.full(len(pk), np.nan)
    s = np.arange(pk[0], pk[-1], PAS); P = np.column_stack([np.interp(s, pk, x), np.interp(s, pk, y)])
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    return {"pk": pk, "x": x, "y": y, "z": z, "s": s, "P": P, "N": np.column_stack([T[:, 1], -T[:, 0]]), "arbre": cKDTree(P)}


def reperer(xy, nom="final"):
    """PK et écart t (droite > 0) des points Lambert-93 sur l'axe `nom`."""
    a = _axe(nom); xy = np.atleast_2d(np.asarray(xy, float)); _, i = a["arbre"].query(xy)
    return a["s"][i], ((xy - a["P"][i]) * a["N"][i]).sum(1)


def convertir(pk, de="releve", vers="final"):
    a = _axe(de); pk = np.atleast_1d(np.asarray(pk, float))
    return reperer(np.column_stack([np.interp(pk, a["pk"], a["x"]), np.interp(pk, a["pk"], a["y"])]), vers)[0]


def z_route(pk, de="releve"):
    """Altitude de l'axe de la chaussée finale au droit d'un PK de relevé."""
    f = _axe("final"); return np.interp(convertir(pk, de, "final"), f["pk"], f["z"])
