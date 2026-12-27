"""Carte des essences au-delà du bord de route : pin, chêne vert ou chêne blanc, tous les 5 m, d'après les photos aériennes (27/12/2026).

    python scripts/essences_du_paysage.py        # -> data/reference/essences_5m.png et essences_5m.json (cloud seulement : scikit-learn)

Le laser ne couvre finement que 60 m de part et d'autre. Au-delà, la forêt est posée par tirage : sans cette carte, chaque arbre
tirait son essence au hasard et les versants n'avaient ni les pinèdes ni les taches de chênes blancs du vrai paysage.
Méthode : les arbres du couloir (data/reference/vegetation_reelle.csv.gz : essence lue sur photo, ou reconnue à plus de 75 %)
apprennent à une forêt de décision la couleur de chaque essence, en couleurs naturelles et en infrarouge, à quatre échelles ;
elle classe ensuite chaque case de 5 m. Image : rouge = part de pin, vert = part de chêne vert, bleu = part de chêne blanc (0 à 255).
Contrôle : tronçons entiers de 300 m mis de côté. Lu par 10b_vegetation_reelle.py et 16_paquet_unreal.py (`parts(x, y)`).
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acr_geo import ROOT  # noqa: E402

REF = ROOT / "data" / "reference"
PAS = 5.0
NOM = ["pin_alep", "chene_vert", "chene_blanc"]


@lru_cache(maxsize=1)
def _carte():
    import cv2
    f = REF / "essences_5m.png"
    if not f.exists():
        return None
    return cv2.imread(str(f))[:, :, ::-1].astype(np.float32) / 255, json.loads((REF / "essences_5m.json").read_text(encoding="utf-8"))


def parts(x, y):
    """Parts (n, 3) de pin, chêne vert et chêne blanc aux points Lambert-93 ; None sans carte."""
    c = _carte()
    if c is None:
        return None
    im, m = c; j = np.clip(((np.asarray(x) - m["x0"]) / m["pas_m"]).astype(int), 0, im.shape[1] - 1); i = np.clip(((m["y1"] - np.asarray(y)) / m["pas_m"]).astype(int), 0, im.shape[0] - 1)
    p = im[i, j]; return p / np.maximum(p.sum(1, keepdims=True), 1e-6)


def _couches():
    """Couches de couleur de l'ortho ramenées à 1 m, lissées à 3, 7 et 21 m : (h, l, n), transformation."""
    import cv2
    import rasterio
    from rasterio.enums import Resampling
    B = []
    for f in ("ortho_20cm.tif", "ortho_irc_20cm.tif"):
        with rasterio.open(ROOT / "data" / "raw" / f) as s:
            h, w = s.height // 5, s.width // 5; a = s.read([1, 2, 3], out_shape=(3, h, w), resampling=Resampling.average).astype(np.float32); t = s.transform
            B += list(a)
    R, G, V, I, R2, G2 = B; n = (I - R2) / np.maximum(I + R2, 1); q = R + G + V + 1; base = [R, G, V, I, R2, n, R / q, G / q, V / q]; out = []
    for k in (3, 7, 21):
        out += [cv2.blur(b, (k, k)) for b in base]
    lum = q / 3; out += [np.sqrt(np.maximum(cv2.blur(lum ** 2, (k, k)) - cv2.blur(lum, (k, k)) ** 2, 0)) for k in (5, 11)]
    return np.stack(out, -1), t.c, t.f


def main():
    import cv2
    from sklearn.ensemble import ExtraTreesClassifier
    from sklearn.model_selection import GroupKFold, cross_val_predict
    F, x0, y1 = _couches()
    with gzip.open(REF / "vegetation_reelle.csv.gz", "rt", encoding="utf-8") as f:
        L = [r for r in csv.DictReader(f) if r["essence"] in NOM and float(r["hauteur_m"]) > 5 and int(r["etage"]) == 1 and (r["source"] != "laser" or float(r["sur"]) > 0.75)]
    x, y = (np.array([float(r[k]) for r in L]) for k in ("x_houppier", "y_houppier")); i, j = (y1 - y).astype(int), (x - x0).astype(int); ok = (i >= 0) & (j >= 0) & (i < F.shape[0]) & (j < F.shape[1])
    X, Y, pk, photo = F[i[ok], j[ok]], np.array([NOM.index(r["essence"]) for r in L])[ok], np.array([float(r["pk_m"]) for r in L])[ok], np.array([r["source"] != "laser" for r in L])[ok]
    cl = ExtraTreesClassifier(160, min_samples_leaf=6, class_weight="balanced", random_state=2, n_jobs=3); P = cross_val_predict(cl, X, Y, groups=(pk // 300).astype(int), cv=GroupKFold(6), method="predict_proba"); juste = P.argmax(1) == Y
    cl.fit(X, Y); h, w = int(F.shape[0] // PAS), int(F.shape[1] // PAS); acc = np.zeros((h, w, 3), np.float32); k = int(PAS); ech = [(1, 1), (1, 3), (3, 1), (3, 3)]
    for a, b in ech:
        acc += cl.predict_proba(F[a:h * k:k, b:w * k:k][:h, :w].reshape(-1, F.shape[2])).reshape(h, w, 3)
    im = np.clip(acc / len(ech) * 255, 0, 255).astype(np.uint8); cv2.imwrite(str(REF / "essences_5m.png"), im[:, :, ::-1])
    m = {"x0": x0, "y1": y1, "pas_m": PAS, "canaux": NOM, "exemples": int(len(Y)), "exemples_lus_sur_photo": int(photo.sum()), "juste_tronçons_mis_de_cote": round(float(juste.mean()), 3),
         "juste_sur_les_arbres_photographies": round(float(juste[photo].mean()), 3), "part_moyenne": [round(float(v), 3) for v in im.reshape(-1, 3).mean(0) / 255]}
    (REF / "essences_5m.json").write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); print(json.dumps(m, ensure_ascii=False))


if __name__ == "__main__":
    main()
