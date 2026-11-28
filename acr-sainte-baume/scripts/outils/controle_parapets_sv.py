"""Contrôle des parapets du relevé sur Street View (cycle 9h, 28/11/2026).

Pour chaque parapet hors tablier choisi (par défaut ceux dont la note dit « vu de loin »), assemble les vues de côté
de Street View prises du même côté entre ses PK (marge de 15 m) et la vue avant prise juste avant son début.
Les PK des vues sont ceux du projet : projection de la position de prise de vue sur l'axe (comme planches_triples.py).
Images de référence seulement : la planche reste dans figures/ (hors dépôt, jamais livrée).
Usage : python scripts/outils/controle_parapets_sv.py [--tous] [--pk 5795 ...]
"""
import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from pyproj import Transformer

RACINE = Path(__file__).resolve().parents[2]
SV = RACINE.parent.parent.parent / "sainte_baume_streetview"
SORTIE = RACINE / "figures" / "controle_parapets_sv"


def captures():
    idx = json.loads((SV / "index.json").read_text(encoding="utf-8"))["captures"]
    caps = [x for x in idx if x.get("fichier") and (SV / x["fichier"]).exists()]
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    ax = np.array([[float(z["x_axe"]), float(z["y_axe"])] for z in r])
    pkax = np.array([float(z["pk_m"]) for z in r])
    tf = Transformer.from_crs(4326, 2154, always_xy=True)
    for x in caps:
        X, Y = tf.transform(x.get("lon_prise", x["lon"]), x.get("lat_prise", x["lat"]))
        x["pk"] = float(pkax[int(np.argmin(np.hypot(ax[:, 0] - X, ax[:, 1] - Y)))])
    return caps


def vignette(im, texte, l=640):
    if im is None:
        im = np.zeros((l, l, 3), np.uint8)
    im = cv2.resize(im, (l, l * im.shape[0] // im.shape[1]))
    cv2.rectangle(im, (0, 0), (l, 34), (0, 0, 0), -1)
    cv2.putText(im, texte, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tous", action="store_true")
    ap.add_argument("--pk", type=float, nargs="*")
    a = ap.parse_args()
    o = json.loads((RACINE / "data" / "reference" / "ouvrages_parapets.json").read_text(encoding="utf-8"))
    caps = captures()
    SORTIE.mkdir(parents=True, exist_ok=True)
    for e in o["parapets_hors_tablier"]:
        for cote in ("gauche", "droite"):
            s = e.get(cote) or {}
            if not isinstance(s, dict) or s.get("type") in (None, "aucun"):
                continue
            pa, pb = float(e["pk_debut_m"]), float(e["pk_fin_m"])
            if a.pk:
                if not any(abs(pa - p) < 1 for p in a.pk):
                    continue
            elif not a.tous and "loin" not in s.get("note", ""):
                continue
            cotes = sorted([x for x in caps if x["regard"] == cote and pa - 15 <= x["pk"] <= pb + 15], key=lambda x: x["pk"])
            avants = sorted([x for x in caps if x["regard"] == "avant" and pa - 90 <= x["pk"] <= pa], key=lambda x: -x["pk"])[:1]
            vues = [vignette(cv2.imread(str(SV / x["fichier"])), f"{x['regard']} PK {x['pk']:.0f}") for x in avants + cotes[:5]]
            if not vues:
                print(f"{pa:.0f}-{pb:.0f} {cote} : aucune vue")
                continue
            while len(vues) % 3:
                vues.append(vignette(None, ""))
            lignes = [np.hstack(vues[i:i + 3]) for i in range(0, len(vues), 3)]
            titre = np.zeros((40, lignes[0].shape[1], 3), np.uint8)
            cv2.putText(titre, f"PARAPET {pa:.0f}-{pb:.0f} {cote} {s.get('type')} {s.get('hauteur_m')} m", (8, 29),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA)
            f = SORTIE / f"parapet_{pa:05.0f}_{cote}.jpg"
            cv2.imwrite(str(f), np.vstack([titre] + lignes), [cv2.IMWRITE_JPEG_QUALITY, 80])
            print(f"{f.name} : {len(cotes)} vues de côté, {len(avants)} avant")


if __name__ == "__main__":
    main()
