"""Contrôle des bords de l'enrobé : photos 360° vers l'avant (ou l'arrière) avec nos deux bords et une grille au sol.

    python scripts/outils/voir_bords.py sortie.jpg 5030 5042 5050:arriere [--taille 1100x700] [--fov 80]

Les PK sont ceux de la chaîne (PK final). Jaune = bord gauche, magenta = bord droit, points rouges = axe tous les 5 m,
points bleus = écart à l'axe tous les mètres (négatif à gauche, positif à droite). Les photos sont hors du dépôt.
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import pk_releve as pr  # noqa: E402
import vues_photos as v  # noqa: E402

LIGNES = list(csv.DictReader(open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8")))
PK = np.array([float(r["pk_m"]) for r in LIGNES])
BORD = {k: np.array([[float(r[f"{a}_{k}"]) for a in "xyz"] for r in LIGNES]) for k in ("axe", "gauche", "droite")}


def vue(demande, largeur=1100, hauteur=700, fov=80, elevation=-12):
    k, regard = (demande.split(":") + ["avant"])[:2]
    i = v.pres(float(pr.convertir(np.array([float(k)]), "final", "releve")[0]))
    cam = v.camera(i, regard, fov, largeur, hauteur, elevation); im = v.image(cam, i)
    pc = pr.reperer(np.array([cam["position"][:2]]))[0][0]; sens = 1 if regard == "avant" else -1
    lo, hi = sorted((pc + 3 * sens, pc + 45 * sens)); s = np.flatnonzero((PK >= lo) & (PK <= hi))
    for n, col in (("gauche", (0, 255, 255)), ("droite", (255, 0, 255))):
        x, y, z = v.pixels(cam, BORD[n][s]); cv2.polylines(im, [np.column_stack([x, y])[z > 1].astype(np.int32)], False, col, 1, cv2.LINE_AA)
    n = BORD["droite"] - BORD["axe"]; n /= np.linalg.norm(n[:, :2], axis=1)[:, None]; T = np.arange(-6, 6.1, 1.0)
    for j in s:
        d = abs(PK[j] - pc)
        if PK[j] % 5 or d > 26:
            continue
        for a, b, t in zip(*v.pixels(cam, BORD["axe"][j] + n[j] * T[:, None])[:2], T):
            if 0 < a < largeur and 0 < b < hauteur:
                axe = t == 0; col = (0, 0, 255) if axe else (255, 255, 0); cv2.circle(im, (int(a), int(b)), 2, col, -1)
                if d < 16 or abs(t) in (0, 4, 6):
                    for e, c in ((3, (0, 0, 0)), (1, col)):          # liseré noir : lisible sur l'herbe claire
                        cv2.putText(im, f"{PK[j]:.0f}" if axe else f"{t:+.0f}", (int(a) + 3, int(b) - 3), 0, 0.42, c, e, cv2.LINE_AA)
    cv2.putText(im, f"PK {pc:.0f} {regard}", (8, 24), 0, 0.7, (0, 0, 0), 5, cv2.LINE_AA)
    cv2.putText(im, f"PK {pc:.0f} {regard}", (8, 24), 0, 0.7, (0, 255, 0), 2, cv2.LINE_AA)
    return im


def planche(demandes, sortie, par_rang=2, **k):
    im = [vue(q, **k) for q in demandes]
    while len(im) % par_rang:
        im.append(np.zeros_like(im[0]))
    cv2.imwrite(str(sortie), np.vstack([np.hstack(im[a:a + par_rang]) for a in range(0, len(im), par_rang)]), [1, 84])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("sortie"); ap.add_argument("vues", nargs="+")
    ap.add_argument("--taille", default="1100x700"); ap.add_argument("--fov", type=float, default=80); a = ap.parse_args()
    L, H = map(int, a.taille.split("x"))
    planche(a.vues, a.sortie, 1 if len(a.vues) == 1 else 2, largeur=L, hauteur=H, fov=a.fov)
