"""Les relevés gardés dans le dépôt vont-ils toujours avec la route calculée ? (28/12/2026)

    python scripts/outils/verifier_accord.py        # code 0 : tout s'accorde ; code 1 : un relevé est à refaire

Trois relevés dépendent des bords de l'enrobé calculés par les étapes 07 à 07c. Le 28/12/2026, vingt corrections de bords relues sur
photo étaient restées dans leur fichier sans passer dans la route, et le relief de la roche datait d'avant les ponts : rien ne le disait.
  1. bords mesurés sur les photos (bords_mesures.csv) et bords de la route finale : moins de 35 cm d'écart, sauf quelques mètres ;
  2. relief de la roche (roche_lidar.npz) : ses colonnes partent bien du bord actuel ;
  3. PK des relevés écrits à la main : même axe que la route actuelle (sinon : outils/suivre_axe.py) ;
  4. images de roche : rangées dans l'ordre où l'étape 16 les découpe ;
  5. terrain lointain (étape 13) : son bord intérieur est bien le bord extérieur du terrain proche (étape 08), sinon de fines fentes à 130 m.
Sur le PC, à lancer après l'étape 07c : la route y est recalculée, elle doit retomber au même endroit.
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "scripts" / "outils"))
import bords_mesures  # noqa: E402
import paquet_roche  # noqa: E402
import pk_releve as pr  # noqa: E402
import roche_lidar as rl  # noqa: E402
import suivre_axe  # noqa: E402


def main():
    fautes = []; dire = lambda ok, t: (print(("  ok   " if ok else "  !!   ") + t), None if ok else fautes.append(t))  # noqa: E731
    with open(ROOT / "data" / "processed" / "chaussee_precise.csv", encoding="utf-8") as f:
        L = list(csv.DictReader(f))
    B = bords_mesures.lire()
    for c in ("gauche", "droite"):
        s, t = pr.reperer(np.array([[float(r[f"x_{c}"]), float(r[f"y_{c}"])] for r in L]), "final"); u, v = pr.reperer(B[c], "final"); o = np.argsort(s); d = np.abs(np.interp(u, s[o], t[o]) - v)[5:-5]
        dire((d > 0.35).sum() <= 25 and d.max() < 0.9, f"bord {c} : écart médian {np.median(d) * 100:.0f} cm avec les bords mesurés, plus de 35 cm sur {(d > 0.35).sum()} m, {d.max():.2f} m au plus")
    R, _ = rl.charger(); V = rl.sol_voisin(); BR = rl.rubans(); P = {c: np.where(R[c][1][..., None], R[c][0], V[c][0]) for c in "gd"}; M = {c: R[c][1] | V[c][1] for c in "gd"}
    for c in "gd":
        k = M[c][:, 0]; n = min(len(k), len(BR[c][0])); k = k[:n]; d = np.linalg.norm(P[c][:n, 0, :2][k] - BR[c][0][:n, :2][k], axis=1)
        dire(len(d) > 0 and np.percentile(d, 99) < 0.30 and d.max() < 0.6, f"roche, côté {'gauche' if c == 'g' else 'droit'} : départ des colonnes à {np.median(d) * 100:.0f} cm du bord actuel (99 % à moins de {np.percentile(d, 99) * 100:.0f} cm, {d.max():.2f} m au plus)")
    if suivre_axe.AXE.exists():
        A = suivre_axe.lire(suivre_axe.AXE); e = np.abs(pr.reperer(A[:, 1:3], "final")[0] - A[:, 0]); dire((e > 0.15).sum() <= 5 and e.max() < 0.6, f"PK des relevés : {np.percentile(e, 99):.2f} m d'écart avec l'axe actuel (99 % des lignes), {e.max():.2f} m au plus")
    L_ = paquet_roche.morceaux(R); place, pages = paquet_roche.ranger(L_)
    try:
        paquet_roche.verifier_ordre(L_, place); dire((paquet_roche.TEX / "roche_photo.json").exists(), f"images de roche : {len(L_)} morceaux sur {pages} planches, dans l'ordre")
    except SystemExit as x:
        dire(False, str(x))
    proche, loin = (ROOT / "modele" / f"{n}.glb" for n in ("terrain", "lointain"))
    if proche.exists() and loin.exists():
        import importlib.util

        from scipy.spatial import cKDTree
        sp = importlib.util.spec_from_file_location("m13", ROOT / "scripts" / "13_paysage_lointain.py"); m13 = importlib.util.module_from_spec(sp); sp.loader.exec_module(m13)
        G = m13.bord_exterieur(proche, {"x0": 0.0, "y0": 0.0, "z0": 0.0})[1]["gltf"].astype(float); d = cKDTree(np.vstack([m["pos"] for m in m13.m14.lire_glb(loin)]).astype(float)).query(G)[0]
        dire((d > 0.002).mean() < 0.001, f"terrain lointain : {(d <= 0.002).mean() * 100:.1f} % du bord du terrain proche s'y retrouve" + ("" if (d > 0.002).mean() < 0.001 else f" ({d.max():.1f} m d'écart au plus) : relancer 13, puis 16"))
    print("Tout s'accorde." if not fautes else f"{len(fautes)} relevé(s) à refaire : voir ci-dessus."); return bool(fautes)


if __name__ == "__main__":
    sys.exit(main())
