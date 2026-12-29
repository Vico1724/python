"""Carte de profondeur de chaque photo 360°, des deux côtés de la route (29/12/2026).

Pourquoi : le laser aérien voit les houppiers, pas les troncs. Les troncs trouvés par triangulation (troncs_photos.py) se mélangent dans les rangées
de pins semblables, et leur largeur est souvent sous-estimée. Un réseau de profondeur (Depth Anything V2 Small, licence Apache 2.0) découpe
chaque tronc net sur le fond ; l'échelle vient du sol laser, que la photo montre au pied des arbres.

  python scripts/profondeur_photos.py lire k n     # venv_torch, cloud seulement : part k sur n des photos (1 s par vue), écrit hors du dépôt
  scripts/troncs_profondeur.py lit ces cartes et en tire les troncs.

Vue : perspective de 110° x 91°, 840 x 602 pixels, centrée à l'horizontale, perpendiculaire à la photo (azimut +90 = gauche de la course, -90 = droite).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parent / "outils"))
SORTIE = Path("/home/user/donnees/panoramax/profondeur"); MODELE = "/home/user/donnees/modeles/Depth-Anything-V2-Small-hf"
W, H, CHAMP = 840, 602, 110.0; F = W / 2 / np.tan(np.radians(CHAMP / 2)); COTES = {"g": 90.0, "d": -90.0}


def rayons(cap):
    """Directions (H, W, 3) des pixels d'une vue horizontale de cap `cap` (degrés, Est-Nord-haut) ; la profondeur d'un point est sa distance le long de l'axe."""
    c = np.radians(cap); av, dr = np.array([np.sin(c), np.cos(c), 0.0]), np.array([np.cos(c), -np.sin(c), 0.0]); u, v = (np.arange(W) + 0.5 - W / 2) / F, (H / 2 - np.arange(H) - 0.5) / F
    return av + u[None, :, None] * dr + v[:, None, None] * np.array([0.0, 0.0, 1.0])


def cap(i, cote):
    import chaussee_photos as cp
    return float(np.degrees(cp.poses()[1][i, 0]) + COTES[cote])


def vue(i, cote, photo=None):
    """Image BVR de la vue, prise dans la photo réduite de moitié."""
    import cv2
    import chaussee_photos as cp
    import photos360 as p3
    ids, q, C, _ = cp.poses(); a = photo if photo is not None else cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_2); az, el, _ = cp.projeter((C[i] + 10 * rayons(cap(i, cote))).reshape(-1, 3), q[i], C[i]); h, l = a.shape[:2]
    return cv2.remap(a, ((az / 360 + 0.5) * l - 0.5).astype(np.float32).reshape(H, W), ((0.5 - el / 180) * h - 0.5).astype(np.float32).reshape(H, W), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def lire(k, n, fils=2):
    import time
    import cv2
    import torch
    import chaussee_photos as cp
    import photos360 as p3
    from transformers import AutoModelForDepthEstimation
    cv2.setNumThreads(1); torch.set_num_threads(fils); SORTIE.mkdir(parents=True, exist_ok=True); net = AutoModelForDepthEstimation.from_pretrained(MODELE).eval(); mo, ec = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225]); ids = cp.poses()[0]; t = time.time(); fait = 0
    for i in range(k, len(ids), n):
        if all((SORTIE / f"{i:04d}_{c}.npy").exists() for c in COTES):
            continue
        a = cv2.imread(str(p3.PHOTOS / "hd" / f"{ids[i]}.jpg"), cv2.IMREAD_REDUCED_COLOR_2)
        for c in COTES:
            x = vue(i, c, a)[..., ::-1].astype(np.float32) / 255; x = np.clip(x * min(1.8, 0.45 / max(float(x.mean()), 0.05)), 0, 1)          # sous-bois sombre : éclairci
            with torch.no_grad():
                d = net(pixel_values=torch.tensor(((x - mo) / ec).transpose(2, 0, 1)[None]).float()).predicted_depth[0].numpy()
            np.save(SORTIE / f"{i:04d}_{c}.npy", d.astype(np.float16))
        fait += 1
        if fait % 50 == 1:
            print(f"{k}/{n} : photo {i}, {fait} faites, {time.time() - t:.0f} s", flush=True)
    print(k, "fini", round(time.time() - t), "s", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["lire"]:
        lire(int(sys.argv[2]), int(sys.argv[3]))
    else:
        print(__doc__)
