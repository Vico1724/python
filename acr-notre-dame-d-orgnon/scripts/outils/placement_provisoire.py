"""Placement PROVISOIRE de la spéciale dans le monde du jeu, pour travailler sans le constructeur du PC (étape 9 faite).

    python scripts/outils/placement_provisoire.py

Le vrai placement est calculé par le constructeur de l'étape 1 (acr-ref stage-build) et relevé par
pc/etape2_unreal/outils/relever_placement.py. Les étapes 150 et 16 découpent le sol d'après lui : après la première
construction sur le PC, relever le placement PUIS refaire 150 et 16, sinon le paquet est refusé.
Ici : l'angle (par pas de 5 degrés) qui laisse le plus de marge autour de la route dans le monde de l'hôte, route centrée.
"""
import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
F = RACINE / "pc" / "etape2_unreal" / "releves" / "placement_etape1.json"
MONDE = {"min_x": -2951.4, "max_x": 1705.4, "min_z": -964.0, "max_z": 2048.0, "min_y": 305.0, "max_y": 684.6}      # celui du Grand Caunet


def main():
    d = json.loads(F.read_text(encoding="utf-8"))
    if "PROVISOIRE" not in d["source"] and "grandcaunet" not in d["source"].lower():
        sys.exit("le placement relevé sur le PC est déjà là : rien à faire")
    o = json.loads(next((RACINE / "export" / "stage_ir").glob("*/stage.json")).read_text(encoding="utf-8"))["coordinates"]["origin"]
    with open(RACINE / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        A = np.array([[float(r["x_axe"]), float(r["y_axe"]), float(r["z_axe"])] for r in csv.DictReader(f)])
    X, Z = A[:, 0] - o["lambert93_x_m"], o["lambert93_y_m"] - A[:, 1]
    best = None
    for th in range(0, 360, 5):
        c, s = math.cos(math.radians(th)), math.sin(math.radians(th)); x, z = c * X + s * Z, -s * X + c * Z
        m = min(MONDE["max_x"] - MONDE["min_x"] - np.ptp(x), MONDE["max_z"] - MONDE["min_z"] - np.ptp(z)) / 2
        if best is None or m > best[0] + 1e-6:
            best = (m, th)
    m, th = best; c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    cx, cz = (X.min() + X.max()) / 2, (Z.min() + Z.max()) / 2; x, z = c * (X - cx) + s * (Z - cz), -s * (X - cx) + c * (Z - cz)
    tx = (MONDE["min_x"] + MONDE["max_x"]) / 2 - (x.min() + x.max()) / 2; tz = (MONDE["min_z"] + MONDE["max_z"]) / 2 - (z.min() + z.max()) / 2
    zmil = (A[:, 2].min() + A[:, 2].max()) / 2 - A[np.abs(np.hypot(X, Z)).argmin(), 2]
    p = {**d["placement"], "theta_deg": th, "cx": round(cx, 4), "cz": round(cz, 4), "tx": round(tx, 4), "tz": round(tz, 4),
         "dy": round((MONDE["min_y"] + MONDE["max_y"]) / 2 - zmil, 3), "slack_m": round(m, 1), "world": MONDE}
    out = {"source": f"PLACEMENT PROVISOIRE calculé dans le cloud le {time.strftime('%d/%m/%Y')} par scripts/outils/placement_provisoire.py : à remplacer par "
                     "celui du constructeur (outils/relever_placement.py) après la première construction, puis refaire les étapes 150 et 16",
           "lecture": d["lecture"], "placement": p, "origine_ir": o}
    F.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"placement provisoire : angle {th}°, marge {m:.0f} m autour de la route, cx {cx:.1f}, cz {cz:.1f}, tx {tx:.1f}, tz {tz:.1f}")


if __name__ == "__main__":
    main()
