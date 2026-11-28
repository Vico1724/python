"""Cycle 9 (28/11/2026) : les « bornes blanches d'environ 1 m » relevées sur la vidéo de course étaient rendues par des blocs
calcaires (faute de maillage de borne connu). Essai du 28/11 (PK 13 000) : gros rochers blancs au bord de la route, là où
Street View (PK 13 009, 13 605) montre des balises blanches de 1 m, des délinéateurs français (type J6).

Le jeu en a une : /Game/Props/AlsaceProps/BollardPlasticA/SM_BollardPlasticA, 16 x 16 cm, 1,18 m de haut posée au sol
(relevé acr-ref). Ce script ajoute le type « balise_j6 » à data/reference/mobilier_bord_de_route.json et convertit les
rochers dont la source parle de borne ou de balise blanche en balises, une tous les 8 m (l'espacement de modélisation du
relevé) ou au nombre relevé. Les rochers convertis sont gardés sous "rochers_convertis_en_balises_cycle9".
Les « bornes béton blanc/gris » restent des blocs (la borne de béton du jeu ne fait que 0,5 m).
Sauvegarde : journal/avant_cycle4/mobilier_bord_de_route_avant_cycle9.json.
Usage : python scripts/outils/balises_cycle9.py
"""
import json
import shutil
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
F = RACINE / "data" / "reference" / "mobilier_bord_de_route.json"
ESPACEMENT_M = 8.0
TYPE = {"maillage_jeu": "/Game/Props/AlsaceProps/BollardPlasticA/SM_BollardPlasticA",
        "description": "balise de bord de route blanche (délinéateur J6), 1,18 m, 16 x 16 cm ; pas de collision (balise souple)",
        "lacet_relatif_deg": 90, "enfoncement_m": 0.0, "bornes_cm": {"min": [-8, -8, 0], "max": [8, 8, 118]}}


def est_balise(r):
    s = (r.get("source", "") + " " + str(r.get("note", ""))).lower()
    return ("borne blanche" in s or "bornes blanches" in s or "balises blanches" in s) and "béton" not in s


def main():
    sauve = RACINE / "journal" / "avant_cycle4" / "mobilier_bord_de_route_avant_cycle9.json"
    if not sauve.exists():
        shutil.copy(F, sauve)
    d = json.loads(F.read_text(encoding="utf-8"))
    d["types"]["balise_j6"] = TYPE
    gardes, convertis, n = [], d.get("rochers_convertis_en_balises_cycle9", []), 0
    for r in d["rochers"]:
        if not est_balise(r):
            gardes.append(r)
            continue
        a, b = float(r["pk_debut_m"]), float(r["pk_fin_m"])
        k = int(r["nombre"]) if r.get("nombre") else max(1, int(round((b - a) / ESPACEMENT_M)) + 1)
        for pk in (np.linspace(a, b, k) if k > 1 else [0.5 * (a + b)]):
            d["objets"].append({"type": "balise_j6", "pk_m": round(float(pk), 1), "cote": r["cote"],
                                "decalage_m": float(r.get("decalage_m", 1.5)), "source": r.get("source", ""),
                                "confiance": r.get("confiance", "moyenne"), "nature": "permanent",
                                "note": "cycle 9 : borne blanche du relevé de course, rendue en balise J6 du jeu au lieu d'un bloc calcaire"})
            n += 1
        convertis.append(r)
    d["rochers"] = gardes
    d["rochers_convertis_en_balises_cycle9"] = convertis
    F.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(convertis)} rochers convertis en {n} balises J6 ; {len(gardes)} rochers gardés")


if __name__ == "__main__":
    main()
