"""Planches triples au même PK : essai en jeu, vidéo de course, image Street View la plus proche (regard avant).

Cycle 2 de La Sainte Baume (20/11/2026). Les deux vidéos sont calées sur la route du projet :
data/processed/calage_<essai>.json (19b_calage_barre.py) et data/processed/calage_course.json (19_calage_video.py).
Chaque planche (1920 x 1080) : en haut l'essai (gauche) et la course (droite), en bas Street View avant (gauche) et
Street View sur le côté le plus proche s'il existe (droite), chacun en 960 x 540, avec le PK et la source écrits.

Usage : python -P scripts/outils/planches_triples.py <vidéo essai> <nom calage essai> <vidéo course>
            [--pas 100] [--debut 0] [--fin 17000] [--sortie figures/compare_<nom>]
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

RACINE = Path(__file__).resolve().parents[2]
SV = RACINE.parents[2] / "sainte_baume_streetview"
L, H = 960, 540


def table(nom):
    c = json.loads((RACINE / "data" / "processed" / f"calage_{nom}.json").read_text(encoding="utf-8"))
    t = np.array(c["table_t_s_pk_m"], float)
    return t[:, 0], np.maximum.accumulate(t[:, 1])


def instant(tt, pp, pk):
    """Premier instant où la vidéo atteint le PK (None hors de la vidéo)."""
    if pk < pp[0] - 1 or pk > pp[-1] + 1:
        return None
    i = int(np.searchsorted(pp, pk))
    i = min(max(i, 1), len(pp) - 1)
    a, b = pp[i - 1], pp[i]
    r = 0.0 if b - a < 1e-6 else (pk - a) / (b - a)
    return float(tt[i - 1] + r * (tt[i] - tt[i - 1]))


def image(cap, t):
    if t is None:
        return None
    cap.set(cv2.CAP_PROP_POS_MSEC, 1000.0 * t)
    ok, im = cap.read()
    return cv2.resize(im, (L, H), interpolation=cv2.INTER_AREA) if ok else None


def vignette(im, texte):
    if im is None:
        im = np.full((H, L, 3), 40, np.uint8)
        texte += " : aucune image"
    else:
        im = cv2.resize(im, (L, H), interpolation=cv2.INTER_AREA) if im.shape[:2] != (H, L) else im.copy()
    cv2.rectangle(im, (0, 0), (L, 34), (0, 0, 0), -1)
    cv2.putText(im, texte, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("essai")
    ap.add_argument("nom")
    ap.add_argument("course")
    ap.add_argument("--pas", type=float, default=100.0)
    ap.add_argument("--debut", type=float, default=0.0)
    ap.add_argument("--fin", type=float, default=17000.0)
    ap.add_argument("--sortie")
    a = ap.parse_args()
    te, pe = table(a.nom)
    tc, pc = table("course")
    ce, cc = cv2.VideoCapture(a.essai), cv2.VideoCapture(a.course)
    idx = json.loads((SV / "index.json").read_text(encoding="utf-8"))["captures"]
    caps = [x for x in idx if x.get("fichier") and (SV / x["fichier"]).exists()]
    # PK du projet : projection de la position de prise de vue sur l'axe (le position_pk_m de l'index est le PK visé)
    import csv
    from pyproj import Transformer
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        r = list(csv.DictReader(f))
    ax = np.array([[float(z["x_axe"]), float(z["y_axe"])] for z in r]); pkax = np.array([float(z["pk_m"]) for z in r])
    tf = Transformer.from_crs(4326, 2154, always_xy=True)
    for x in caps:
        X, Y = tf.transform(x.get("lon_prise", x["lon"]), x.get("lat_prise", x["lat"]))
        x["position_pk_m"] = float(pkax[int(np.argmin(np.hypot(ax[:, 0] - X, ax[:, 1] - Y)))])
    avant = [x for x in caps if x["regard"] == "avant"]
    cotes = [x for x in caps if x["regard"] in ("gauche", "droite")]
    out = RACINE / (a.sortie or f"figures/compare_{a.nom}")
    out.mkdir(parents=True, exist_ok=True)
    liste = []
    for pk in np.arange(a.debut, a.fin + 1e-6, a.pas):
        je, jc = image(ce, instant(te, pe, pk)), image(cc, instant(tc, pc, pk))
        sv_a = min(avant, key=lambda x: abs(x["position_pk_m"] - pk), default=None)
        sv_c = min(cotes, key=lambda x: abs(x["position_pk_m"] - pk), default=None)
        if sv_a is not None and abs(sv_a["position_pk_m"] - pk) > 60:
            sv_a = None
        if sv_c is not None and abs(sv_c["position_pk_m"] - pk) > 60:
            sv_c = None
        ia = cv2.imread(str(SV / sv_a["fichier"])) if sv_a else None
        ic = cv2.imread(str(SV / sv_c["fichier"])) if sv_c else None
        haut = np.hstack([vignette(je, f"ESSAI PK {pk:.0f}"), vignette(jc, f"COURSE PK {pk:.0f}")])
        bas = np.hstack([vignette(ia, f"STREET VIEW avant PK {sv_a['position_pk_m']:.0f} ({sv_a.get('date_prise', '')})" if sv_a else "STREET VIEW avant"),
                         vignette(ic, f"STREET VIEW {sv_c['regard']} PK {sv_c['position_pk_m']:.0f}" if sv_c else "STREET VIEW cote")])
        f = out / f"pk_{int(pk):05d}.jpg"
        cv2.imwrite(str(f), np.vstack([haut, bas]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        liste.append({"pk_m": float(pk), "fichier": f.name, "essai": je is not None, "course": jc is not None,
                      "street_view_avant": sv_a["fichier"] if sv_a else None, "street_view_cote": sv_c["fichier"] if sv_c else None})
    (out / "index.json").write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(liste)} planches -> {out}")


if __name__ == "__main__":
    main()
