"""Murs, parapets et points douteux contrôlés sur Street View (PC seulement : la clé Google y est restée). Repris de La Sainte Baume (28/12/2026).

    python scripts/outils/controle_parapets_sv.py --sv <dossier des captures Street View> [--pk 141 5030 ...]

Pour chaque mur des trois ponts, chaque muret (murets.json) et chaque ligne de docs/releve/points_a_verifier_street_view.md, assemble les captures prises
du même côté (marge de 15 m) et la vue avant prise juste avant. Le dossier est celui que remplit l'outil Street View du skill : index.json, liste
« captures » avec fichier, regard (avant, gauche, droite), lon et lat. Les planches restent dans figures/controle_parapets_sv/, hors dépôt : images de
référence, jamais livrées. Les PK affichés sont ceux de la chaîne (« PK final »).
"""
import argparse
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from pyproj import Transformer

RACINE = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(RACINE / "scripts"))
import pk_releve  # noqa: E402

SORTIE = RACINE / "figures" / "controle_parapets_sv"; REF = RACINE / "data" / "reference"; COTE = {"g": "gauche", "d": "droite"}


def captures(sv):
    c = [x for x in json.loads((sv / "index.json").read_text(encoding="utf-8"))["captures"] if x.get("fichier") and (sv / x["fichier"]).exists()]
    X, Y = Transformer.from_crs(4326, 2154, always_xy=True).transform([x.get("lon_prise", x["lon"]) for x in c], [x.get("lat_prise", x["lat"]) for x in c])
    for x, pk in zip(c, pk_releve.reperer(np.column_stack([X, Y]), "final")[0]):
        x["pk"] = float(pk)
    return c


def lieux():
    """[(pk début, pk fin, côté, titre)] en PK final."""
    L = [(float(m["pk_debut_m"]), float(m["pk_fin_m"]), COTE[m["cote"]], "muret") for m in json.loads((REF / "murets.json").read_text(encoding="utf-8"))["murets"]]
    for m in json.loads((REF / "ponts.json").read_text(encoding="utf-8"))["murs"]:
        a, b = pk_releve.convertir(np.array([min(m["points"]["pk"]), max(m["points"]["pk"])]), "releve", "final"); L.append((a, b, COTE[m["cote"][0]], f"mur du pont ({m['pont']})"))
    for ligne in (RACINE / "docs" / "releve" / "points_a_verifier_street_view.md").read_text(encoding="utf-8").splitlines():
        q = re.match(r"\|\s*(\d[^|]*)\|([^|]*)\|([^|]*)\|", ligne)
        if q:
            n = [float(v) for v in re.findall(r"\d+", q[1])]; a, b = pk_releve.convertir(np.array([min(n), max(n)]), "releve", "final")
            L += [(a, b, c, q[3].strip()) for c in ("gauche", "droite") if c in q[2] or "les deux" in q[2]]
    return sorted(L)


def vignette(im, texte, l=640):
    im = np.zeros((l, l, 3), np.uint8) if im is None else cv2.resize(im, (l, l * im.shape[0] // im.shape[1])); cv2.rectangle(im, (0, 0), (l, 34), (0, 0, 0), -1); cv2.putText(im, texte, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2, cv2.LINE_AA); return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sv", required=True, type=Path); ap.add_argument("--pk", type=float, nargs="*"); a = ap.parse_args(); C = captures(a.sv); SORTIE.mkdir(parents=True, exist_ok=True)
    for p0, p1, cote, titre in lieux():
        if a.pk and not any(p0 - 5 <= p <= p1 + 5 for p in a.pk):
            continue
        vues = sorted((x for x in C if x["regard"] == cote and p0 - 15 <= x["pk"] <= p1 + 15), key=lambda x: x["pk"])[:5]; vues = sorted((x for x in C if x["regard"] == "avant" and p0 - 90 <= x["pk"] <= p0), key=lambda x: -x["pk"])[:1] + vues
        if not vues:
            print(f"{p0:.0f}-{p1:.0f} {cote} : aucune vue ({titre})"); continue
        V = [vignette(cv2.imread(str(a.sv / x["fichier"])), f"{x['regard']} PK {x['pk']:.0f}") for x in vues]; V += [vignette(None, "")] * (-len(V) % 3); R = [np.hstack(V[i:i + 3]) for i in range(0, len(V), 3)]; t = np.zeros((40, R[0].shape[1], 3), np.uint8)
        cv2.putText(t, f"PK {p0:.0f}-{p1:.0f} {cote}", (8, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA); f = SORTIE / f"pk_{p0:05.0f}_{cote}.jpg"; cv2.imwrite(str(f), np.vstack([t] + R), [cv2.IMWRITE_JPEG_QUALITY, 80]); print(f"{f.name} : {len(vues)} vues ; {titre}")


if __name__ == "__main__":
    main()
