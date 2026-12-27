"""Compare la surface de la chaussée (data/processed/chaussee_precise.csv) aux points « sol » du LiDAR brut.

    python scripts/outils/controle_chaussee_lidar.py [--detail]

Pour chaque point au sol tombant sur l'enrobé : écart = altitude mesurée - altitude de la route (axe, bord gauche, bord
droit reliés par des droites). Donne la médiane, l'écart absolu médian et les tronçons où la route s'écarte du relevé.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lidar_brut as lb  # noqa: E402
from acr_geo import OUT  # noqa: E402


def lire(f=OUT / "chaussee_precise.csv"):
    with open(f, encoding="utf-8") as h:
        L = list(csv.DictReader(h))
    return {k: np.array([float(r[k]) for r in L]) for k in L[0] if k not in ("source", "zone")}


def residus(R, marge=0.25):
    """PK, écart à l'axe et résidu vertical de chaque point sol sur l'enrobé."""
    from scipy.spatial import cKDTree
    A = np.column_stack([R["x_axe"], R["y_axe"]]); G = np.column_stack([R["x_gauche"], R["y_gauche"]]); D = np.column_stack([R["x_droite"], R["y_droite"]])
    tg = np.gradient(A, axis=0); tg /= np.linalg.norm(tg, axis=1)[:, None]; nr = np.column_stack([tg[:, 1], -tg[:, 0]]); arbre = cKDTree(A); out = []
    for k in np.arange(R["pk_m"][0] - 5, R["pk_m"][-1] + 5, 400):
        Q = lb.troncon(k - 15, k + 415); m = np.isin(Q["classe"], (2, 17)); P = Q["xyz"][m]
        d, i = arbre.query(P[:, :2], distance_upper_bound=6.0); ok = np.isfinite(d); P, i = P[ok], i[ok]
        v = P[:, :2] - A[i]; u = (v * tg[i]).sum(1); t = (v * nr[i]).sum(1)
        j = np.clip(i + np.sign(u).astype(int), 0, len(A) - 1); pas = np.maximum(np.linalg.norm(A[j] - A[i], axis=1), 1e-6); f = np.clip(np.abs(u) / pas, 0, 1)
        I = lambda q: (1 - f) * q[i] + f * q[j]
        lg, ld = np.linalg.norm(G - A, axis=1), np.linalg.norm(D - A, axis=1); g, dd = I(lg), I(ld)
        za = I(R["z_axe"]); z = np.where(t < 0, za + (I(R["z_gauche"]) - za) * (-t / g), za + (I(R["z_droite"]) - za) * (t / dd))
        s = I(R["pk_m"]); w = (t > -g + marge) & (t < dd - marge) & (s >= k) & (s < k + 400)
        out.append(np.column_stack([s[w], t[w], (P[:, 2] - z)[w], (t / np.where(t < 0, g, dd))[w]]))
    return np.vstack(out)


if __name__ == "__main__":
    R = lire(); E = residus(R); r = E[:, 2]; es = (E[:, 0] > 0) & (E[:, 0] < 5860)
    print(f"{len(r)} points sol sur l'enrobé ; écart médian {np.median(r[es]) * 100:+.1f} cm, écart absolu médian {np.median(np.abs(r[es])) * 100:.1f} cm, "
          f"9e décile {np.percentile(np.abs(r[es]), 90) * 100:.1f} cm")
    for n, a, b in (("gauche", -1, -0.5), ("axe", -0.3, 0.3), ("droite", 0.5, 1)):
        q = r[es & (E[:, 3] > a) & (E[:, 3] < b)]; print(f"  {n} : {np.median(q) * 100:+.1f} cm, |e| médian {np.median(np.abs(q)) * 100:.1f} cm")
    L = []
    for k in range(-120, 6160, 5):
        for n, a, b in (("G", -1, -0.4), ("C", -0.4, 0.4), ("D", 0.4, 1)):
            q = r[(E[:, 0] >= k) & (E[:, 0] < k + 5) & (E[:, 3] > a) & (E[:, 3] < b)]
            if len(q) >= 8 and abs(np.median(q)) > 0.06: L.append((k, n, round(float(np.median(q)) * 100)))
    print(f"{len(L)} cases de 5 m (sur {3 * 1256}) à plus de 6 cm :", L if "--detail" in sys.argv else L[:60])
